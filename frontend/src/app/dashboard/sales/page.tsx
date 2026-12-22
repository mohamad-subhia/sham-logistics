"use client";

import { redirect } from "next/navigation";

/** Legacy route — CRM lives under platform control center. */
export default function LegacySalesRedirectPage() {
  redirect("/admin/crm");
}
