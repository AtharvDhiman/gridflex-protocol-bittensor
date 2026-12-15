import Link from "./site-link";
import Image from "next/image";
export function Brand() {
  return <Link href="/" aria-label="GridFlex home" className="brand">
    <Image src="/gridflex-mark.svg" alt="" width={32} height={32} unoptimized/>
    <span>GridFlex <small>Protocol</small></span>
  </Link>;
}
