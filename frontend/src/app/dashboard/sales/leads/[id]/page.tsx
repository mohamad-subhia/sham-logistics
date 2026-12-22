"use client";

import { redirect } from "next/navigation";
import { useParams } from "next/navigation";

/** Legacy route — CRM lives under platform control center. */
export default function LegacySalesLeadRedirectPage() {
  const params = useParams();
  const id = params.id as string;
  redirect(`/admin/crm/leads/${id}`);
}
