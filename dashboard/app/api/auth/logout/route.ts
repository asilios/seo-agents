import { NextResponse } from "next/server";
import { appOrigin } from "@/lib/config";
import { clearSession } from "@/lib/session";

export async function POST(req: Request) {
  await clearSession();
  return NextResponse.redirect(new URL("/login", appOrigin(req.url)), 303);
}
