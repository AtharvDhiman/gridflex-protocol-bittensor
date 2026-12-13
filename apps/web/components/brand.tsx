import Link from "next/link";
export function Brand() {
  return <Link href="/" aria-label="GridFlex home" className="brand">
    <svg width="30" height="27" viewBox="0 0 30 27" fill="none" aria-hidden="true">
      <path d="m3 19 9-16h5L8 19H3Zm5 5L20 3h5L13 24H8Zm9 0L27 6v9l-5 9h-5Z" fill="currentColor"/>
    </svg><span>GridFlex <small>Protocol</small></span>
  </Link>;
}
