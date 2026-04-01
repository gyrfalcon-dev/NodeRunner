import type { Metadata } from "next";

import "./globals.css";

export const metadata: Metadata = {
  title: "NodeRunner",
  description: "Network-driven project planning with progression systems.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body className="scanlines">{children}</body>
    </html>
  );
}

