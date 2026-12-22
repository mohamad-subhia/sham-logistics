"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import axios from "axios";
import {
  AlertCircle,
  Building2,
  CheckCircle2,
  RefreshCw,
  Save,
  Sparkles,
  Users,
  Zap,
} from "lucide-react";

import { InviteMemberForm } from "@/components/settings/InviteMemberForm";
import { TenantLogoField } from "@/components/settings/TenantLogoField";
import { ProfileAvatarField } from "@/components/settings/ProfileAvatarField";
import { PermissionDenied } from "@/components/PermissionDenied";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { PageHeader } from "@/components/ui/PageHeader";
import { SectionCard } from "@/components/ui/SectionCard";
import { StatPill } from "@/components/ui/StatPill";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { formatLimit } from "@/lib/pricingDisplay";
import { formatTenantPlanLabel } from "@/lib/workspacePlan";
import { getRoleRedirect } from "@/lib/auth";
import { isTenantDirectoryMember } from "@/lib/roleAccess";
import type { UserRole } from "@/types/index";
import { apiClient } from "@/lib/api";
import {
  canAccessSettingsPage,
  canEditTenantSettings,
  canInviteTenantMembers,
  canViewBillingInSettings,
  canViewTeamMembers,
  translateRoleLabel,
} from "@/lib/settingsPermissions";
import { apiErrorFromUnknown, formatDate } from "@/lib/utils";
import { trimValue } from "@/lib/formValidation";

interface Tenant {
  id: string;
  name: string;
  slug: string;
  plan: string;
  is_active: boolean;
  logo_url: string | null;
  website: string | null;
  max_shipments: number;
  max_users: number;
  ai_enabled: boolean;
  real_time_tracking: boolean;
  features: Record<string, unknown>;
  shipment_count: number;
  user_count: number;
  created_at: string;
  updated_at: string;
}

interface Member {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  is_verified: boolean;
  created_at: string;
}

export default function SettingsPage() {
  const { user, refreshUser } = useAuth();
  const { t, language } = useLanguage();

  const canAccess = canAccessSettingsPage(user);
  const canEdit = canEditTenantSettings(user);
  const showTeam = canViewTeamMembers(user);
  const showInvite = canInviteTenantMembers(user);
  const showBillingLink = canViewBillingInSettings(user);

  const textAlign = language === "ar" ? "text-right" : "text-left";
  const locale = language === "en" ? "en-US" : "ar-SY";

  const FEATURE_FLAGS = useMemo(
    () => [
      {
        key: "route_optimization",
        label: t("settings.flag.route.label"),
        description: t("settings.flag.route.desc"),
      },
      {
        key: "predictive_analytics",
        label: t("settings.flag.pred.label"),
        description: t("settings.flag.pred.desc"),
      },
      {
        key: "custom_branding",
        label: t("settings.flag.brand.label"),
        description: t("settings.flag.brand.desc"),
      },
      {
        key: "webhooks",
        label: t("settings.flag.hooks.label"),
        description: t("settings.flag.hooks.desc"),
      },
    ],
    [t],
  );

  const [tenant, setTenant] = useState<Tenant | null>(null);
  const [members, setMembers] = useState<Member[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [forbidden, setForbidden] = useState(false);
  const [savedAt, setSavedAt] = useState<Date | null>(null);
  const [nameError, setNameError] = useState<string | null>(null);

  const [name, setName] = useState("");
  const [website, setWebsite] = useState("");
  const [logoUrl, setLogoUrl] = useState("");
  const [aiEnabled, setAiEnabled] = useState(true);
  const [realTime, setRealTime] = useState(true);
  const [features, setFeatures] = useState<Record<string, boolean>>({});

  const applyTenant = useCallback(
    (tn: Tenant) => {
      setTenant(tn);
      setName(tn.name);
      setWebsite(tn.website || "");
      setLogoUrl(tn.logo_url || "");
      setAiEnabled(tn.ai_enabled);
      setRealTime(tn.real_time_tracking);
      const normalized: Record<string, boolean> = {};
      FEATURE_FLAGS.forEach((f) => {
        normalized[f.key] = Boolean(tn.features?.[f.key]);
      });
      setFeatures(normalized);
    },
    [FEATURE_FLAGS],
  );

  const load = useCallback(async () => {
    if (!canAccess) return;
    setLoading(true);
    setError(null);
    setForbidden(false);
    try {
      const tn = await apiClient.getMyTenant();
      applyTenant(tn);
      if (showTeam) {
        const m = await apiClient.listTenantMembers();
        setMembers(
          (m || []).filter((row: Member) =>
            isTenantDirectoryMember(row.role as UserRole),
          ),
        );
      } else {
        setMembers([]);
      }
    } catch (err: unknown) {
      if (axios.isAxiosError(err) && err.response?.status === 403) {
        setForbidden(true);
      } else {
        setError(apiErrorFromUnknown(err, t("settings.loadFailed")));
      }
    } finally {
      setLoading(false);
    }
  }, [applyTenant, canAccess, showTeam, t]);

  useEffect(() => {
    if (canAccess) void load();
    else setLoading(false);
  }, [canAccess, load]);

  async function handleSave(e: FormEvent) {
    e.preventDefault();
    if (!canEdit) return;
    if (!trimValue(name)) {
      setNameError(t("validation.required"));
      return;
    }
    setNameError(null);
    setSaving(true);
    setError(null);
    try {
      const updated = await apiClient.updateMyTenant({
        name: name.trim(),
        website: website.trim() || undefined,
        logo_url: logoUrl.trim() || undefined,
        ai_enabled: aiEnabled,
        real_time_tracking: realTime,
        features,
      });
      applyTenant(updated);
      setSavedAt(new Date());
    } catch (err: unknown) {
      setError(apiErrorFromUnknown(err, t("settings.saveFailed")));
    } finally {
      setSaving(false);
    }
  }

  if (!user) {
    return (
      <div className="flex items-center justify-center min-h-[60vh] text-text-muted">
        {t("common.loadingSettings")}
      </div>
    );
  }

  if (!canAccess) {
    return <PermissionDenied reason="role" homeHref={getRoleRedirect(user)} />;
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[60vh] text-text-muted">
        {t("common.loadingSettings")}
      </div>
    );
  }

  if (forbidden) {
    return <PermissionDenied reason="role" homeHref={getRoleRedirect(user)} />;
  }

  if (!tenant) {
    return (
      <Card className="text-center py-8 space-y-4">
        <p className="text-status-danger">
          {error || t("settings.tenantFailed")}
        </p>
        <Button variant="secondary" size="sm" onClick={() => void load()}>
          <RefreshCw size={14} />
          {t("common.refresh")}
        </Button>
      </Card>
    );
  }

  return (
    <form onSubmit={handleSave} className="mx-auto max-w-[1400px] space-y-6">
      <PageHeader
        eyebrow={t("settings.eyebrow")}
        eyebrowIcon={Building2}
        title={tenant.name}
        description={t("settings.desc")}
        meta={
          <>
            <StatPill
              label={t("common.status")}
              value={
                tenant.is_active ? t("common.active") : t("common.suspended")
              }
              tone={tenant.is_active ? "success" : "danger"}
            />
            <StatPill
              icon={Sparkles}
              label={t("settings.pillPlan")}
              value={formatTenantPlanLabel(tenant.plan, t)}
              tone="accent"
            />
            {showTeam ? (
              <StatPill
                icon={Users}
                label={t("settings.pillMembers")}
                value={tenant.user_count}
                tone="info"
              />
            ) : null}
          </>
        }
        actions={
          <>
            {showBillingLink ? (
              <Button
                type="button"
                variant="outline"
                size="md"
                onClick={() => {
                  window.location.href = "/dashboard/billing";
                }}
              >
                {t("sidebar.billing")}
              </Button>
            ) : null}
            {canEdit ? (
              <Button
                type="submit"
                variant="primary"
                size="md"
                isLoading={saving}
              >
                <Save size={16} />
                {t("common.saveChanges")}
              </Button>
            ) : null}
          </>
        }
      />

      {!canEdit ? (
        <div className="rounded-xl border border-border-light bg-bg-secondary/40 px-4 py-3 text-sm text-text-muted">
          {t("settings.readOnly")}
        </div>
      ) : null}

      {error && (
        <div className="flex items-center justify-between gap-3 rounded-xl border border-status-danger/30 bg-status-danger/10 px-4 py-3 text-sm text-status-danger">
          <div className="flex items-center gap-3">
            <AlertCircle size={18} />
            {error}
          </div>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => void load()}
          >
            <RefreshCw size={14} />
            {t("common.refresh")}
          </Button>
        </div>
      )}

      {savedAt && (
        <div className="flex items-center gap-3 rounded-xl border border-status-success/30 bg-status-success/10 px-4 py-3 text-sm text-status-success">
          <CheckCircle2 size={18} />
          {t("settings.saved")} {savedAt.toLocaleTimeString(locale)}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <SectionCard
          className="lg:col-span-2"
          title={t("settings.org.title")}
          description={t("settings.org.desc")}
          icon={Building2}
          tone="accent"
        >
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Field
              label={t("settings.field.company")}
              error={nameError ?? undefined}
            >
              <Input
                value={name}
                onChange={(e) => {
                  setName(e.target.value);
                  if (nameError) setNameError(null);
                }}
                disabled={!canEdit || saving}
                placeholder={t("settings.field.company")}
              />
            </Field>
            <Field label={t("settings.field.slug")}>
              <Input
                value={tenant.slug}
                disabled
                readOnly
                placeholder={t("settings.field.slug")}
              />
            </Field>
            <Field label={t("settings.field.website")}>
              <Input
                type="url"
                value={website}
                onChange={(e) => setWebsite(e.target.value)}
                disabled={!canEdit}
                placeholder={t("settings.field.website")}
              />
            </Field>
            <ProfileAvatarField
              avatarUrl={user?.avatar_url}
              disabled={saving}
              onUpdated={async () => {
                await refreshUser();
              }}
              labels={{
                title: t("settings.field.avatar"),
                dropHint: t("settings.field.avatarDropHint"),
                browse: t("settings.field.avatarUpload"),
                uploading: t("settings.field.avatarUploading"),
                previewAlt: t("settings.field.avatarPreview"),
                uploadFailed: t("settings.field.avatarUploadFailed"),
                fileTypes: t("settings.field.avatarFileTypes"),
              }}
            />
            <TenantLogoField
              logoUrl={logoUrl}
              disabled={!canEdit || saving}
              onLogoUrlChange={setLogoUrl}
              onUploaded={(tn) => {
                if (tenant)
                  applyTenant({ ...tenant, logo_url: tn.logo_url ?? null });
              }}
              labels={{
                title: t("settings.field.logo"),
                upload: t("settings.field.logoUpload"),
                uploading: t("settings.field.logoUploading"),
                urlLabel: t("settings.field.logoUrl"),
                urlHint: t("settings.field.logoHint"),
                previewAlt: t("settings.field.logoPreview"),
                remove: t("settings.field.logoRemove"),
                uploadFailed: t("settings.field.logoUploadFailed"),
                fileTypes: t("settings.field.logoFileTypes"),
                dropHint: t("settings.field.logoDropHint"),
                browse: t("settings.field.logoUpload"),
              }}
            />
          </div>
        </SectionCard>

        <SectionCard
          title={t("settings.plan.title")}
          description={t("settings.plan.desc")}
          icon={Sparkles}
          tone="accent"
        >
          <p className="mb-3 text-xs text-text-muted">
            {t("settings.plan.readOnly")}
          </p>
          <div className="space-y-2.5">
            <Stat
              label={t("settings.plan.activeShipments")}
              value={tenant.shipment_count}
            />
            <Stat
              label={t("settings.plan.teamMembers")}
              value={tenant.user_count}
            />
            <Stat
              label={t("settings.plan.maxShipments")}
              value={formatLimit(
                tenant.max_shipments,
                t("common.unlimited"),
                locale,
              )}
            />
            <Stat
              label={t("settings.plan.maxUsers")}
              value={formatLimit(
                tenant.max_users,
                t("common.unlimited"),
                locale,
              )}
            />
          </div>
          <div className="mt-4 pt-4 border-t border-border-light text-xs text-text-muted">
            {t("settings.plan.createdAt")}{" "}
            {formatDate(tenant.created_at, "long")}
          </div>
        </SectionCard>
      </div>

      <SectionCard
        title={t("settings.platform.title")}
        description={t("settings.platform.desc")}
        icon={Zap}
        tone="info"
      >
        {canEdit ? (
          <div className="space-y-2">
            <ToggleRow
              label={t("settings.ai.label")}
              description={t("settings.ai.desc")}
              enabled={aiEnabled}
              onChange={setAiEnabled}
            />
            <ToggleRow
              label={t("settings.rt.label")}
              description={t("settings.rt.desc")}
              enabled={realTime}
              onChange={setRealTime}
            />
          </div>
        ) : (
          <div className="space-y-2">
            <ReadOnlyBadgeRow
              label={t("settings.ai.label")}
              description={t("settings.ai.desc")}
              enabled={aiEnabled}
              enabledLabel={t("settings.status.enabled")}
              disabledLabel={t("settings.status.disabled")}
            />
            <ReadOnlyBadgeRow
              label={t("settings.rt.label")}
              description={t("settings.rt.desc")}
              enabled={realTime}
              enabledLabel={t("settings.status.enabled")}
              disabledLabel={t("settings.status.disabled")}
            />
          </div>
        )}

        {canEdit ? (
          <div className="mt-5 pt-5 border-t border-border-light">
            <h3 className="mb-3 text-[11px] font-semibold tracking-[0.14em] text-text-muted">
              {t("settings.flags")}
            </h3>
            <div className="space-y-2">
              {FEATURE_FLAGS.map((f) => (
                <ToggleRow
                  key={f.key}
                  label={f.label}
                  description={f.description}
                  enabled={features[f.key] || false}
                  onChange={(v) =>
                    setFeatures((prev) => ({ ...prev, [f.key]: v }))
                  }
                />
              ))}
            </div>
          </div>
        ) : null}
      </SectionCard>

      {showTeam ? (
        <SectionCard
          title={`${t("settings.team.title")} · ${members.length}`}
          description={t("settings.team.desc")}
          icon={Users}
          tone="accent"
          bleed
        >
          {showInvite ? (
            <div className="px-5 pb-5 border-b border-border-light">
              <InviteMemberForm onInvited={() => void load()} />
            </div>
          ) : null}

          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead
                className={`${textAlign} text-[10px] uppercase tracking-[0.14em] text-text-muted border-b border-border-light bg-bg-secondary/30`}
              >
                <tr>
                  <th className="px-5 py-3 font-semibold">
                    {t("common.name")}
                  </th>
                  <th className="px-5 py-3 font-semibold">
                    {t("common.email")}
                  </th>
                  <th className="px-5 py-3 font-semibold">
                    {t("common.role")}
                  </th>
                  <th className="px-5 py-3 font-semibold">
                    {t("common.status")}
                  </th>
                  <th className="px-5 py-3 font-semibold">
                    {t("common.joined")}
                  </th>
                </tr>
              </thead>
              <tbody>
                {members.map((m) => (
                  <tr
                    key={m.id}
                    className="border-b border-border-light/50 hover:bg-bg-secondary/40 transition-colors"
                  >
                    <td className="px-5 py-3">
                      <div className="flex items-center gap-3">
                        <div className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-br from-accent/20 to-brand-primary/10 border border-border-light text-xs font-bold text-accent">
                          {m.full_name
                            ?.split(" ")
                            .map((n) => n[0])
                            .slice(0, 2)
                            .join("")
                            .toUpperCase() || "?"}
                        </div>
                        <span className="font-medium text-text-primary">
                          {m.full_name}
                        </span>
                      </div>
                    </td>
                    <td className="px-5 py-3 text-text-secondary">{m.email}</td>
                    <td className="px-5 py-3">
                      <Badge variant="info">
                        {translateRoleLabel(m.role, t)}
                      </Badge>
                    </td>
                    <td className="px-5 py-3">
                      {m.is_active ? (
                        <span className="inline-flex items-center gap-1.5 text-xs font-medium text-status-success">
                          <span className="h-1.5 w-1.5 rounded-full bg-status-success" />
                          {t("common.active")}
                        </span>
                      ) : (
                        <Badge variant="default">{t("common.inactive")}</Badge>
                      )}
                    </td>
                    <td className="px-5 py-3 text-text-muted text-xs">
                      {formatDate(m.created_at)}
                    </td>
                  </tr>
                ))}
                {members.length === 0 && (
                  <tr>
                    <td
                      colSpan={5}
                      className="px-5 py-12 text-center text-text-muted"
                    >
                      {t("settings.team.empty")}
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </SectionCard>
      ) : null}
    </form>
  );
}

function Field({
  label,
  error,
  children,
}: {
  label: string;
  error?: string;
  children: React.ReactNode;
}) {
  return (
    <label className="block space-y-1.5">
      <span className="text-[11px] font-semibold uppercase tracking-[0.14em] text-text-muted">
        {label}
      </span>
      {children}
      {error ? (
        <span className="text-xs text-status-danger">{error}</span>
      ) : null}
    </label>
  );
}

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="flex items-center justify-between rounded-lg border border-border-light bg-bg-secondary/40 px-3 py-2 text-sm">
      <span className="text-text-muted">{label}</span>
      <span className="font-mono font-semibold text-text-primary">{value}</span>
    </div>
  );
}

function ReadOnlyBadgeRow({
  label,
  description,
  enabled,
  enabledLabel,
  disabledLabel,
}: {
  label: string;
  description?: string;
  enabled: boolean;
  enabledLabel: string;
  disabledLabel: string;
}) {
  return (
    <div className="flex items-start justify-between gap-3 py-2">
      <div>
        <div className="text-sm font-medium text-text-primary">{label}</div>
        {description ? (
          <div className="text-xs text-text-muted">{description}</div>
        ) : null}
      </div>
      <Badge variant={enabled ? "success" : "default"}>
        {enabled ? enabledLabel : disabledLabel}
      </Badge>
    </div>
  );
}

function ToggleRow({
  label,
  description,
  enabled,
  onChange,
}: {
  label: string;
  description?: string;
  enabled: boolean;
  onChange: (v: boolean) => void;
}) {
  return (
    <div className="flex items-start justify-between gap-3 py-2">
      <div>
        <div className="text-sm font-medium text-text-primary">{label}</div>
        {description && (
          <div className="text-xs text-text-muted">{description}</div>
        )}
      </div>
      <button
        type="button"
        onClick={() => onChange(!enabled)}
        className={`relative inline-flex h-6 w-11 flex-shrink-0 items-center rounded-full transition-colors ${
          enabled ? "bg-accent" : "bg-bg-card border border-border-light"
        }`}
      >
        <span
          className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
            enabled ? "translate-x-6" : "translate-x-1"
          }`}
        />
      </button>
    </div>
  );
}
