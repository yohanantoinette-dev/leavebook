"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { homeFor, useSession } from "@/lib/session";
import type { User } from "@/lib/types";
import { ErrorBox, Loading } from "./ui";

/** Frame for every signed-in page. It sends people who do not belong here somewhere useful.
 *  This is for convenience only: the API enforces who may do what. */
export function Shell({
  title,
  role,
  children,
}: {
  title: string;
  role?: User["role"];
  children: (user: User, today: string) => ReactNode;
}) {
  const { session, error, retry, signOut } = useSession();
  const [signOutError, setSignOutError] = useState("");
  const router = useRouter();
  const path = usePathname();
  const user = session?.user;
  const allowed = user && (!role || user.role === role);

  useEffect(() => {
    if (!session) return;
    if (!user) {
      const query = new URLSearchParams({ next: path, ...(session.expired && { expired: "1" }) });
      router.replace(`/login?${query}`);
    }
    else if (!allowed) router.replace(homeFor(user));
  }, [session, user, allowed, router, path]);

  if (error) return <main className="page"><ErrorBox message={error.message} onRetry={retry} /></main>;
  if (!session || !user || !allowed) return <main className="page"><Loading /></main>;

  const links =
    user.role === "manager"
      ? [{ href: "/review", label: "Team requests" }]
      : [
          { href: "/requests", label: "My leave" },
          { href: "/requests/new", label: "Request leave" },
        ];

  return (
    <>
      <title>{`${title} | Leavebook`}</title>
      <a className="skip" href="#content">Skip to content</a>
      <header className="topbar">
        <Link className="brand" href={homeFor(user)}>Leavebook</Link>
        <nav aria-label="Main">
          {links.map((link) => (
            <Link key={link.href} href={link.href} aria-current={path === link.href ? "page" : undefined}>
              {link.label}
            </Link>
          ))}
        </nav>
        <div className="who">
          <span>{user.name}, {user.role}</span>
          <button
            className="quiet"
            onClick={() => signOut().catch((caught: Error) => setSignOutError(caught.message))}
          >
            Sign out
          </button>
        </div>
      </header>
      <main className="page" id="content">
        {signOutError && <ErrorBox message={signOutError} />}
        {children(user, session.today)}
      </main>
    </>
  );
}
