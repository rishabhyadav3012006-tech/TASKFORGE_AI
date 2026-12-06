import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "TASKFORGE AI — Intelligent Coding Task Generation & Validation",
  description:
    "Transform existing repositories into validated, reproducible coding challenges with automated tests and quality analytics.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="font-sans antialiased selection:bg-indigo-100 selection:text-indigo-900">
        {children}
      </body>
    </html>
  );
}
