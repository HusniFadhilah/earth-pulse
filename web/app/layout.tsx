import "@fontsource/inter/400.css";
import "@fontsource/inter/600.css";
import "@fontsource/space-grotesk/700.css";
import "@fontsource/jetbrains-mono/400.css";
import "./globals.css";
import type { ReactNode } from "react";
import { AppProvider } from "@/lib/core";
import { Shell } from "@/components/ui";

export const metadata = { title: "EARTH PULSE", description: "A Living Planet. Measured Through Time." };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="id">
      <body>
        <AppProvider>
          <Shell>{children}</Shell>
        </AppProvider>
      </body>
    </html>
  );
}
