import type { Metadata } from "next";
import "./globals.css";
import Providers from "./providers";
import Sidebar from "@/components/sidebar";

export const metadata: Metadata = {
  title: "NeuroBrain | AI Creative Intelligence",
  description: "AI-powered attention heatmap analysis and conversion rate optimization recommendations for marketing creatives.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="antialiased min-h-screen bg-background text-foreground">
        <Providers>
          {/* Main App Layout shell */}
          <div className="flex">
            {/* Left Sidebar navigation */}
            <Sidebar />
            
            {/* Right Main content window */}
            <main className="flex-1 min-h-screen pl-64 transition-all duration-200">
              <div className="p-6 md:p-8 max-w-7xl mx-auto">
                {children}
              </div>
            </main>
          </div>
        </Providers>
      </body>
    </html>
  );
}
