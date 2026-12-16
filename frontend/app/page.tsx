"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { Shell } from "@/components/Shell";
import { Loading } from "@/components/ui";
import { homeFor } from "@/lib/session";

function Forward({ to }: { to: string }) {
  const router = useRouter();
  useEffect(() => router.replace(to), [router, to]);
  return <Loading />;
}

export default function Home() {
  return <Shell title="Home">{(user) => <Forward to={homeFor(user)} />}</Shell>;
}
