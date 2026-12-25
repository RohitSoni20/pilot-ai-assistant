import type { Metadata } from "next";
import "./globals.css";
export const metadata:Metadata={title:"Pilot — Client workspace",description:"A calm, client-scoped workspace for account conversations and memory."};
export default function RootLayout({children}:{children:React.ReactNode}){return <html lang="en"><body>{children}</body></html>;}
