import type { Metadata } from "next";
import { Suspense } from "react";
import { LoginView } from "@/views/auth/LoginView";

export const metadata: Metadata = { title: "Sign in" };

export default function Page(props: PageProps<"/login">) {
  return (
    <Suspense>
      <LoginView searchParams={props.searchParams} />
    </Suspense>
  );
}
