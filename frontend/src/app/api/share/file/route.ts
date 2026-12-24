import { readFile, rm } from "node:fs/promises";
import path from "node:path";
import { tmpdir } from "node:os";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const STAGING_TTL_MS = 10 * 60 * 1000;
const STAGING_DIRECTORY = path.join(tmpdir(), "studyvault-share-intake");

type ShareMetadata = {
  createdAt: number;
  filename: string;
};

function validToken(value: unknown): value is string {
  return typeof value === "string" && /^[a-f0-9]{64}$/.test(value);
}

function isMissingFile(cause: unknown) {
  return (
    cause instanceof Error &&
    "code" in cause &&
    cause.code === "ENOENT"
  );
}

async function getToken(request: Request) {
  const body: unknown = await request.json().catch(() => null);
  return body && typeof body === "object" && "token" in body
    ? body.token
    : null;
}

export async function POST(request: Request) {
  const token = await getToken(request);
  if (!validToken(token)) {
    return Response.json({ detail: "Shared PDF is no longer available." }, { status: 404 });
  }

  const metadataPath = path.join(STAGING_DIRECTORY, `${token}.json`);
  const pdfPath = path.join(STAGING_DIRECTORY, `${token}.pdf`);
  try {
    const metadata = JSON.parse(
      await readFile(metadataPath, "utf8"),
    ) as ShareMetadata;
    if (Date.now() - metadata.createdAt > STAGING_TTL_MS) {
      await Promise.all([
        rm(metadataPath, { force: true }),
        rm(pdfPath, { force: true }),
      ]);
      return Response.json(
        { detail: "This shared PDF expired. Share it again from your phone." },
        { status: 410 },
      );
    }
    const content = await readFile(pdfPath);
    return new Response(new Uint8Array(content), {
      headers: {
        "Content-Type": "application/pdf",
        "Content-Length": String(content.length),
        "X-StudyVault-Filename": encodeURIComponent(metadata.filename),
        "Cache-Control": "private, no-store",
        "Referrer-Policy": "no-referrer",
        "X-Content-Type-Options": "nosniff",
      },
    });
  } catch (cause) {
    if (isMissingFile(cause)) {
      return Response.json(
        { detail: "Shared PDF is no longer available. Share it again." },
        { status: 404 },
      );
    }
    throw cause;
  }
}

export async function DELETE(request: Request) {
  const token = await getToken(request);
  if (!validToken(token)) {
    return Response.json({ detail: "Shared PDF is no longer available." }, { status: 404 });
  }
  await Promise.all([
    rm(path.join(STAGING_DIRECTORY, `${token}.json`), { force: true }),
    rm(path.join(STAGING_DIRECTORY, `${token}.pdf`), { force: true }),
  ]);
  return new Response(null, {
    status: 204,
    headers: { "Cache-Control": "no-store" },
  });
}
