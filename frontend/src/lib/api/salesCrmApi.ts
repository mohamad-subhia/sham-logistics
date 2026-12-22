import { http } from "@/lib/api/http";

export interface SalesDashboard {
  new_inquiries: number;
  open_leads: number;
  pending_activations: number;
  converted_leads: number;
  recent_inquiries: Inquiry[];
  recent_leads: Lead[];
}

export interface Inquiry {
  id: string;
  inquiry_type: string;
  status: string;
  contact_name: string;
  company_name?: string | null;
  phone?: string | null;
  email: string;
  requested_plan?: string | null;
  message: string;
  lead_source: string;
  assigned_to_user_id?: string | null;
  lead_id?: string | null;
  response_message?: string | null;
  created_at: string;
}

export interface Lead {
  id: string;
  contact_name: string;
  company_name?: string | null;
  phone?: string | null;
  email: string;
  requested_plan?: string | null;
  billing_cycle?: string | null;
  activation_status?: string | null;
  rejection_reason?: string | null;
  message?: string | null;
  lead_source: string;
  status: string;
  assigned_to_user_id?: string | null;
  registration_tenant_id?: string | null;
  converted_tenant_id?: string | null;
  inquiry_id?: string | null;
  approved_at?: string | null;
  created_at: string;
}

export interface ActivityItem {
  id: string;
  activity_type: string;
  actor_user_id?: string | null;
  details?: Record<string, unknown> | null;
  created_at: string;
}

export interface PublicContactPayload {
  inquiry_type: "contact_sales" | "request_demo" | "pricing_inquiry";
  contact_name: string;
  company_name?: string;
  phone?: string;
  email: string;
  requested_plan?: string;
  message: string;
}

export async function submitPublicContact(payload: PublicContactPayload) {
  const response = await http.post("/public/sales/contact", payload);
  return response.data;
}

export async function getDashboard(): Promise<SalesDashboard> {
  const response = await http.get<SalesDashboard>("/sales-ops/dashboard");
  return response.data;
}

export async function getInquiries(): Promise<{
  items: Inquiry[];
  total: number;
}> {
  const response = await http.get<{ items: Inquiry[]; total: number }>(
    "/sales-ops/inquiries",
  );
  return response.data;
}

export async function getLeads(): Promise<{ items: Lead[]; total: number }> {
  const response = await http.get<{ items: Lead[]; total: number }>(
    "/sales-ops/leads",
  );
  return response.data;
}

export async function getLead(leadId: string): Promise<Lead> {
  const response = await http.get<Lead>(`/sales-ops/leads/${leadId}`);
  return response.data;
}

export async function assignLead(leadId: string, assignedToUserId: string) {
  await http.patch(`/sales-ops/leads/${leadId}/assign`, {
    assigned_to_user_id: assignedToUserId,
  });
}

export async function updateLeadStatus(leadId: string, status: string) {
  await http.patch(`/sales-ops/leads/${leadId}/status`, { status });
}

export async function getLeadActivity(leadId: string): Promise<ActivityItem[]> {
  const response = await http.get<{ items: ActivityItem[] }>(
    `/sales-ops/leads/${leadId}/activity`,
  );
  return response.data.items;
}

export async function respondToInquiry(
  inquiryId: string,
  responseMessage: string,
  sendEmail = true,
) {
  await http.post(`/sales-ops/inquiries/${inquiryId}/respond`, {
    response_message: responseMessage,
    send_email: sendEmail,
  });
}

export async function convertInquiry(inquiryId: string) {
  await http.post(`/sales-ops/inquiries/${inquiryId}/convert`);
}

export async function approveTenant(leadId: string) {
  await http.post(`/sales-ops/leads/${leadId}/approve-tenant`);
}

export async function submitForAdmin(leadId: string) {
  await http.post(`/sales-ops/leads/${leadId}/submit-for-admin`);
}

export async function rejectRegistration(leadId: string, reason: string) {
  await http.post(`/sales-ops/leads/${leadId}/reject`, { reason });
}

export const salesCrmApi = {
  submitPublicContact,
  getDashboard,
  getInquiries,
  getLeads,
  getLead,
  assignLead,
  updateLeadStatus,
  getLeadActivity,
  respondToInquiry,
  convertInquiry,
  approveTenant,
  submitForAdmin,
  rejectRegistration,
};
