import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: 'PlanPop 3D -- See your floor plan in 3D',
  description: 'Upload a 2D floor plan and get a walkable 3D model in minutes. No special software needed. Download as GLB or OBJ.',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}): React.ReactElement {
  return (
    <html lang="en" className="scroll-smooth">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
      </head>
      <body className="min-h-screen antialiased">
        {children}
      </body>
    </html>
  );
}
