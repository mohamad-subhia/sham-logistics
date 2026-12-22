import { http } from "@/lib/api/http";
import type { User } from "@/types/index";

export async function listRecipientShipments(): Promise<{
  items: any[];
  total: number;
}> {
  const response = await http.get<{ items: any[]; total: number }>(
    "/customer/shipments",
  );
  return response.data;
}

export const customerApi = {
  listRecipientShipments,
};
