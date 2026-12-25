import type { MetadataRoute } from "next";
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Thalaimurai",
    short_name: "Thalaimurai",
    description: "Every object has a story.",
    id: "/",
    scope: "/",
    start_url: "/",
    display: "standalone",
    background_color: "#F4EBDB",
    theme_color: "#805538",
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
        purpose: "any",
      },
      { src: "/icon.svg", sizes: "any", type: "image/svg+xml", purpose: "any" },
    ],
  };
}
