import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import "./globals.css";

const GeistSans=localFont({src:[{path:"./fonts/Geist-Regular.woff2",weight:"400"},{path:"./fonts/Geist-Medium.woff2",weight:"500"},{path:"./fonts/Geist-SemiBold.woff2",weight:"600"}],variable:"--font-geist-sans",display:"swap"});
export const viewport: Viewport = {width:"device-width",initialScale:1,viewportFit:"cover"};
export const metadata: Metadata = {title:{default:"GridFlex Protocol",template:"%s · GridFlex"},
  description:"Competing algorithms. Independently verified energy dispatch.",
  icons:{icon:{url:"/gridflex-mark.svg",type:"image/svg+xml"}}};
export default function RootLayout({children}: Readonly<{children: React.ReactNode}>) {
  return <html lang="en" className={GeistSans.variable}><body>{children}</body></html>;
}
