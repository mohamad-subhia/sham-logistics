import { http } from "@/lib/api/http";

export type ImageVariant = "thumb" | "medium" | "original";

export type StoredFile = {
  file_id: string;
  id: string;
  tenant_id: string;
  user_id?: string | null;
  company_id?: string | null;
  shipment_id?: string | null;
  file_url: string;
  storage_key: string;
  file_type: string;
  content_type: string;
  file_size: number;
  original_filename?: string | null;
  is_public: boolean;
  version_count?: number;
  variant_keys?: Record<string, string> | null;
  created_at: string;
};

export type FileAccess = {
  url: string;
  expires_in: number;
  variant: string;
  storage_key: string;
};

export type UploadSession = {
  session_id: string;
  upload_url: string;
  method: string;
  headers: Record<string, string>;
  storage_key: string;
  pending_file_id: string;
  expires_at: string;
};

export type UploadProgressHandler = (percent: number) => void;

async function uploadMultipart(
  path: string,
  file: File,
  onProgress?: UploadProgressHandler,
): Promise<StoredFile> {
  const form = new FormData();
  form.append("file", file);
  const response = await http.post<StoredFile>(path, form, {
    headers: { "Content-Type": "multipart/form-data" },
    onUploadProgress: (evt) => {
      if (!onProgress || !evt.total) return;
      onProgress(Math.round((evt.loaded * 100) / evt.total));
    },
  });
  return response.data;
}

export async function createUploadSession(payload: {
  file_type: string;
  content_type: string;
  original_filename?: string;
  shipment_id?: string;
}): Promise<UploadSession> {
  const response = await http.post<UploadSession>("/files/upload-sessions", payload);
  return response.data;
}

export async function completeUploadSession(
  sessionId: string,
): Promise<StoredFile> {
  const response = await http.post<{ file: StoredFile }>(
    `/files/upload-sessions/${sessionId}/complete`,
  );
  return response.data.file;
}

/** Direct PUT to R2 then confirm with backend. */
export async function directUpload(
  payload: {
    file_type: string;
    content_type: string;
    original_filename?: string;
    shipment_id?: string;
  },
  file: File,
  onProgress?: UploadProgressHandler,
): Promise<StoredFile> {
  const session = await createUploadSession(payload);
  await new Promise<void>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open(session.method || "PUT", session.upload_url);
    Object.entries(session.headers || {}).forEach(([k, v]) => {
      xhr.setRequestHeader(k, v);
    });
    xhr.upload.onprogress = (evt) => {
      if (onProgress && evt.lengthComputable) {
        onProgress(Math.round((evt.loaded * 100) / evt.total));
      }
    };
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) resolve();
      else if (xhr.status === 0) reject(new Error("R2 upload network error"));
      else reject(new Error(`R2 upload failed (${xhr.status})`));
    };
    xhr.onerror = () => reject(new Error("R2 upload network error"));
    xhr.send(file);
  });
  return completeUploadSession(session.session_id);
}

/**
 * Browser → R2 PUT requires bucket CORS. On Cloudflare quick tunnels that is often
 * missing; fall back to multipart upload via the API (server → R2, no browser CORS).
 */
async function directUploadWithFallback(
  payload: {
    file_type: string;
    content_type: string;
    original_filename?: string;
    shipment_id?: string;
  },
  file: File,
  multipartPath: string,
  onProgress?: UploadProgressHandler,
): Promise<StoredFile> {
  try {
    return await directUpload(payload, file, onProgress);
  } catch (err) {
    const message = err instanceof Error ? err.message : "";
    const blocked =
      message.includes("network error") ||
      message.includes("failed (0)") ||
      message.toLowerCase().includes("cors");
    if (!blocked && !message.includes("R2 upload failed (0)")) {
      throw err;
    }
    return uploadMultipart(multipartPath, file, onProgress);
  }
}

export async function getFileAccess(
  fileId: string,
  variant: ImageVariant = "medium",
  expiresIn?: number,
): Promise<FileAccess> {
  const response = await http.get<FileAccess>(`/files/${fileId}/access`, {
    params: { variant, expires_in: expiresIn },
  });
  return response.data;
}

export async function uploadProfileImage(
  file: File,
  onProgress?: UploadProgressHandler,
): Promise<StoredFile> {
  if (file.type.startsWith("image/")) {
    return directUploadWithFallback(
      {
        file_type: "profile_image",
        content_type: file.type,
        original_filename: file.name,
      },
      file,
      "/files/profile",
      onProgress,
    );
  }
  return uploadMultipart("/files/profile", file, onProgress);
}

export async function uploadCompanyLogo(
  file: File,
  onProgress?: UploadProgressHandler,
): Promise<StoredFile> {
  if (file.type.startsWith("image/")) {
    return directUploadWithFallback(
      {
        file_type: "company_logo",
        content_type: file.type,
        original_filename: file.name,
      },
      file,
      "/files/company-logo",
      onProgress,
    );
  }
  return uploadMultipart("/files/company-logo", file, onProgress);
}

export async function uploadShipmentImage(
  shipmentId: string,
  file: File,
  onProgress?: UploadProgressHandler,
): Promise<StoredFile> {
  if (file.type.startsWith("image/")) {
    return directUploadWithFallback(
      {
        file_type: "shipment_image",
        content_type: file.type,
        original_filename: file.name,
        shipment_id: shipmentId,
      },
      file,
      `/files/shipments/${shipmentId}/images`,
      onProgress,
    );
  }
  return uploadMultipart(
    `/files/shipments/${shipmentId}/images`,
    file,
    onProgress,
  );
}

export async function listShipmentImages(
  shipmentId: string,
): Promise<{ items: StoredFile[]; total: number }> {
  const response = await http.get<{ items: StoredFile[]; total: number }>(
    `/files/shipments/${shipmentId}/images`,
  );
  return response.data;
}

export async function uploadProductImage(
  file: File,
  onProgress?: UploadProgressHandler,
): Promise<StoredFile> {
  return directUploadWithFallback(
    {
      file_type: "product_image",
      content_type: file.type,
      original_filename: file.name,
    },
    file,
    "/files/products",
    onProgress,
  );
}

export async function uploadVideo(
  file: File,
  onProgress?: UploadProgressHandler,
): Promise<StoredFile> {
  return directUploadWithFallback(
    {
      file_type: "video",
      content_type: file.type,
      original_filename: file.name,
    },
    file,
    "/files/videos",
    onProgress,
  );
}

export async function uploadExportDocument(
  file: File,
  onProgress?: UploadProgressHandler,
): Promise<StoredFile> {
  return directUploadWithFallback(
    {
      file_type: "export_document",
      content_type: file.type,
      original_filename: file.name,
    },
    file,
    "/files/exports",
    onProgress,
  );
}

export async function getPrivateDownloadUrl(fileId: string): Promise<string> {
  const access = await getFileAccess(fileId, "original");
  return access.url;
}

export async function listFileVersions(fileId: string) {
  const response = await http.get<{ items: unknown[]; total: number }>(
    `/files/${fileId}/versions`,
  );
  return response.data;
}

export async function activateFileVersion(
  fileId: string,
  versionId: string,
): Promise<StoredFile> {
  const response = await http.post<StoredFile>(
    `/files/${fileId}/versions/${versionId}/activate`,
  );
  return response.data;
}

export const filesApi = {
  createUploadSession,
  completeUploadSession,
  directUpload,
  getFileAccess,
  uploadProfileImage,
  uploadCompanyLogo,
  uploadShipmentImage,
  listShipmentImages,
  uploadProductImage,
  uploadVideo,
  uploadExportDocument,
  getPrivateDownloadUrl,
  listFileVersions,
  activateFileVersion,
};
