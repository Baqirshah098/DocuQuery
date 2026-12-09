import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "DocuQuery",
  description: "Grounded AI answers from your PDF documents",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head />
      <body>{children}</body>
    </html>
  );
}
