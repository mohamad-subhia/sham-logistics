"use client";

import { Fragment, useEffect, useMemo, useState } from "react";
import { Check, X } from "lucide-react";
import { rbacApi } from "@/lib/api/rbacApi";
import { PERMISSION_GROUPS, HIGHLIGHT_ROLES } from "@/lib/permissionMatrix";
import { roleLabel } from "@/lib/userPermissions";
import { useLanguage } from "@/context/LanguageContext";
import { apiErrorFromUnknown } from "@/lib/utils";
import type { UserRole } from "@/types/index";

export function PermissionMatrixPanel() {
  const { t } = useLanguage();
  const [matrix, setMatrix] = useState<Record<string, string[]>>({});
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      try {
        const data = await rbacApi.getPermissionMatrix();
        if (!cancelled) setMatrix(data.matrix ?? {});
      } catch (err) {
        if (!cancelled)
          setError(apiErrorFromUnknown(err, t("users.loadFailed")));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [t]);

  const roles = useMemo(
    () =>
      HIGHLIGHT_ROLES.filter((r) => matrix[r]).length > 0
        ? HIGHLIGHT_ROLES.filter((r) => matrix[r])
        : (Object.keys(matrix) as UserRole[]).slice(0, 6),
    [matrix],
  );

  if (loading) {
    return (
      <div className="py-8 text-center text-sm text-text-muted">
        {t("common.loading")}
      </div>
    );
  }

  if (error) {
    return <p className="text-sm text-status-danger">{error}</p>;
  }

  return (
    <div className="overflow-x-auto rounded-xl border border-border-light">
      <table className="min-w-full text-sm">
        <thead>
          <tr className="border-b border-border-light bg-bg-secondary/60 text-text-muted">
            <th className="px-4 py-3 text-start font-medium">
              {t("users.permissionMatrix")}
            </th>
            {roles.map((role) => (
              <th
                key={role}
                className="px-3 py-3 text-center font-medium whitespace-nowrap"
              >
                {roleLabel(role, t)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {PERMISSION_GROUPS.map((group) => (
            <Fragment key={group.labelKey}>
              <tr className="bg-bg-card/40">
                <td
                  colSpan={roles.length + 1}
                  className="px-4 py-2 text-xs font-semibold uppercase tracking-wide text-text-muted"
                >
                  {t(group.labelKey)}
                </td>
              </tr>
              {group.permissions.map((perm) => (
                <tr key={perm} className="border-t border-border-light/60">
                  <td className="px-4 py-2 font-mono text-xs text-text-secondary">
                    {perm}
                  </td>
                  {roles.map((role) => {
                    const allowed = matrix[role]?.includes(perm);
                    return (
                      <td
                        key={`${role}-${perm}`}
                        className="px-3 py-2 text-center"
                      >
                        {allowed ? (
                          <Check
                            size={16}
                            className="mx-auto text-status-success"
                          />
                        ) : (
                          <X size={16} className="mx-auto text-text-muted/40" />
                        )}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </Fragment>
          ))}
        </tbody>
      </table>
    </div>
  );
}
