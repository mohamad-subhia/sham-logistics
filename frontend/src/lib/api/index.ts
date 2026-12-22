import { authApi } from "@/lib/api/authApi";
import { customerApi } from "@/lib/api/customerApi";
import { shipmentApi } from "@/lib/api/shipmentApi";
import { trackingApi } from "@/lib/api/trackingApi";
import { analyticsApi } from "@/lib/api/analyticsApi";
import { aiApi } from "@/lib/api/aiApi";
import { billingApi } from "@/lib/api/billingApi";
import { tenantApi } from "@/lib/api/tenantApi";
import { adminApi } from "@/lib/api/adminApi";
import { geocodingApi } from "@/lib/api/geocodingApi";
import { filesApi } from "@/lib/api/filesApi";

export { API_BASE_URL, http, refreshAccessToken } from "@/lib/api/http";
export type { ApiErrorKind } from "@/lib/api/errors";
export {
  AppHttpError,
  formatApiErrorDetail,
  resolveUserFacingApiError,
  toAppHttpError,
} from "@/lib/api/errors";

export { authApi } from "@/lib/api/authApi";
export { customerApi } from "@/lib/api/customerApi";
export { shipmentApi } from "@/lib/api/shipmentApi";
export { trackingApi } from "@/lib/api/trackingApi";
export { analyticsApi } from "@/lib/api/analyticsApi";
export { aiApi } from "@/lib/api/aiApi";
export { billingApi } from "@/lib/api/billingApi";
export { tenantApi } from "@/lib/api/tenantApi";
export { adminApi } from "@/lib/api/adminApi";
export { geocodingApi } from "@/lib/api/geocodingApi";
export { filesApi } from "@/lib/api/filesApi";
export type { StoredFile } from "@/lib/api/filesApi";
export { warehouseApi } from "@/lib/api/warehouseApi";
export { notificationApi } from "@/lib/api/notificationApi";
export { auditApi } from "@/lib/api/auditApi";

/**
 * Singleton facade — **unchanged method names** for existing pages (Phase 1).
 * Prefer importing `{ shipmentApi }` etc. in new code.
 */
class APIClient {
  private static instance: APIClient | null = null;

  static getInstance(): APIClient {
    if (!APIClient.instance) APIClient.instance = new APIClient();
    return APIClient.instance;
  }

  login = authApi.login;
  register = authApi.register;
  registerPortal = authApi.registerPortal;
  refresh = authApi.refreshSession;
  me = authApi.getCurrentUser;
  logout = authApi.logoutSession;

  inviteTenantMember = tenantApi.inviteTenantMember;
  listRecipientShipments = customerApi.listRecipientShipments;

  listShipments = shipmentApi.listShipments;
  createShipment = shipmentApi.createShipment;
  getShipment = shipmentApi.getShipment;
  updateShipment = shipmentApi.updateShipment;
  updateShipmentStatus = shipmentApi.updateShipmentStatus;
  assignDriver = shipmentApi.assignDriver;
  getShipmentTracking = shipmentApi.getShipmentTracking;
  getPublicShipment = shipmentApi.getPublicShipment;
  getPublicTrackingHistory = shipmentApi.getPublicTrackingHistory;
  getShipmentTrackingQrBlob = shipmentApi.getShipmentTrackingQrBlob;
  notifyShipmentTracking = shipmentApi.notifyShipmentTracking;

  getTrackingHistory = trackingApi.getTrackingHistory;
  updateLocation = trackingApi.updateLocation;

  getAnalyticsOverview = analyticsApi.getAnalyticsOverview;
  getShipmentVolume = analyticsApi.getShipmentVolume;
  getDelayAnalytics = analyticsApi.getDelayAnalytics;
  listShipmentAiAnalyses = aiApi.listShipmentAiAnalyses;

  getPricingPlans = billingApi.getPricingPlans;
  getSubscription = billingApi.getSubscription;
  createCheckout = billingApi.createCheckout;
  cancelSubscription = billingApi.cancelSubscription;
  reactivateSubscription = billingApi.reactivateSubscription;
  getUsageMetrics = billingApi.getUsageMetrics;
  createBillingPortalSession = billingApi.createBillingPortalSession;

  getMyTenant = tenantApi.getMyTenant;
  updateMyTenant = tenantApi.updateMyTenant;
  uploadTenantLogo = tenantApi.uploadTenantLogo;
  listTenantMembers = tenantApi.listTenantMembers;

  listTenants = adminApi.listTenants;
  getSystemHealth = adminApi.getSystemHealth;

  resolveLocation = geocodingApi.resolveLocation;
}

export const apiClient = APIClient.getInstance();
export default apiClient;
