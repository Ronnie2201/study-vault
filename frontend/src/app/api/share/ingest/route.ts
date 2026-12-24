import { randomBytes } from "node:crypto";
import { mkdir, readFile, readdir, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const MAX_FILE_BYTES = 20 * 1024 * 1024;
const STAGING_TTL_MS = 10 * 60 * 1000;
const STAGING_DIRECTORY = path.join(tmpdir(), "studyvault-share-intake");

type ShareMetadata = {
  createdAt: number;
  filename: string;
};

function jsonError(detail: string, status: number) {
  return Response.json(
    { detail },
    {
      status,
      headers: {
        "Cache-Control": "no-store",
        "Referrer-Policy": "no-referrer",
      },
    },
  );
}

async function removeStagedPDF(token: string) {
  await Promise.all([
    rm(path.join(STAGING_DIRECTORY, `${token}.pdf`), { force: true }),
    rm(path.join(STAGING_DIRECTORY, `${token}.json`), { force: true }),
  ]);
}

async function cleanExpiredPDFs() {
  await mkdir(STAGING_DIRECTORY, { recursive: true });
  const entries = await readdir(STAGING_DIRECTORY, { withFileTypes: true });
  for (const entry of entries) {
    if (!entry.isFile() || !entry.name.endsWith(".json")) continue;
    const token = entry.name.slice(0, -".json".length);
    if (!/^[a-f0-9]{64}$/.test(token)) continue;
    let metadata: ShareMetadata;
    try {
      metadata = JSON.parse(
        await readFile(path.join(STAGING_DIRECTORY, entry.name), "utf8"),
      ) as ShareMetadata;
    } catch {
      await removeStagedPDF(token);
      continue;
    }
    if (
      !Number.isFinite(metadata.createdAt) ||
      Date.now() - metadata.createdAt > STAGING_TTL_MS
    ) {
      await removeStagedPDF(token);
    }
  }
}

function safeFilename(value: string) {
  const basename = value.replace(/\\/g, "/").split("/").pop() ?? "";
  const cleaned = basename.replace(/[\u0000-\u001f\u007f]/g, "").trim();
  return cleaned.slice(0, 255) || "shared.pdf";
}

export async function POST(request: Request) {
  const contentLength = Number(request.headers.get("content-length"));
  if (Number.isFinite(contentLength) && contentLength > MAX_FILE_BYTES + 1_048_576) {
    return jsonError("The shared PDF exceeds the 20 MB upload limit.", 413);
  }

  let form: FormData;
  try {
    form = await request.formData();
  } catch {
    return jsonError("The shared PDF form could not be read.", 400);
  }
  const candidates = form.getAll("files");
  if (candidates.length !== 1 || !(candidates[0] instanceof File)) {
    return jsonError("Share one PDF at a time.", 400);
  }
  const file = candidates[0];
  const filename = safeFilename(file.name);
  if (path.extname(filename).toLowerCase() !== ".pdf") {
    return jsonError("Only PDF files can be shared into StudyVault.", 415);
  }
  if (file.size > MAX_FILE_BYTES) {
    return jsonError("The shared PDF exceeds the 20 MB upload limit.", 413);
  }

  const content = new Uint8Array(await file.arrayBuffer());
  const header = new TextDecoder().decode(content.subarray(0, 1024));
  if (!content.length || !header.includes("%PDF-")) {
    return jsonError("The shared file is not a valid PDF.", 422);
  }

  await cleanExpiredPDFs();
  const token = randomBytes(32).toString("hex");
  const pdfPath = path.join(STAGING_DIRECTORY, `${token}.pdf`);
  const metadataPath = path.join(STAGING_DIRECTORY, `${token}.json`);
  await writeFile(pdfPath, content, { flag: "wx" });
  try {
    const metadata: ShareMetadata = { createdAt: Date.now(), filename };
    await writeFile(metadataPath, JSON.stringify(metadata), { flag: "wx" });
  } catch (cause) {
    await rm(pdfPath, { force: true });
    throw cause;
  }

  return new Response(null, {
    status: 303,
    headers: {
      Location: `/share/claim#${token}`,
      "Cache-Control": "no-store",
      "Referrer-Policy": "no-referrer",
    },
  });
}
