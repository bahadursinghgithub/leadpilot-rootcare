"use client";

import dynamic from "next/dynamic";

// three.js only runs in the browser, and loading it later keeps the first paint fast.
const DataScape = dynamic(() => import("./DataScape"), { ssr: false });

export default function HeroScene() {
  return <DataScape />;
}
