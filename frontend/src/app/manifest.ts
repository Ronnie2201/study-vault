import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "StudyVault - Student Knowledge Manager",
    short_name: "StudyVault",
    description: "Keep study notes, course PDFs, and deadlines together.",
    start_url: "/dashboard",
    scope: "/",
    display: "standalone",
    background_color: "#f8faf8",
    theme_color: "#176b55",
    icons: [
      {
        src: "/icon-192.png",
        sizes: "192x192",
        type: "image/png",
        purpose: "any",
      },
      {
        src: "/icon-512.png",
        sizes: "512x512",
        type: "image/png",
        purpose: "maskable",
      },
    ],
    share_target: {
      action: "/api/share/ingest",
      method: "POST",
      enctype: "multipart/form-data",
      params: {
        title: "title",
        text: "text",
        url: "url",
        files: [
          {
            name: "files",
            accept: ["application/pdf", ".pdf"],
          },
        ],
      },
    },
  };
}
