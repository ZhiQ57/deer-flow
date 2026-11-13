"use client";

import {
  BoxIcon,
  CheckCircle2Icon,
  FilterIcon,
  InfoIcon,
  LayersIcon,
  Loader2Icon,
  PanelsTopLeftIcon,
  PencilIcon,
  ShieldQuestionIcon,
  SigmaIcon,
  TargetIcon,
  UsersIcon,
  ZapIcon,
  type LucideIcon,
} from "lucide-react";
import { type ReactNode, useEffect, useRef, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useI18n } from "@/core/i18n/hooks";
import { type Translations } from "@/core/i18n/locales";
import {
  buildIntentRevisionRequest,
  QUERY_TYPES,
  type QueryIntentArtifact,
  type QueryIntentLabels,
  RESULT_FORMATS,
  TIME_GRANULARITIES,
} from "@/core/messages/data-query";
import { cn } from "@/lib/utils";

const UNSET_OPTION = "__unspecified__";

type EditableSection =
  | "query_title"
  | "query_objects"
  | "query_type"
  | "business_metrics"
  | "analysis_dimensions"
  | "filters"
  | "presentation";

type EditingState = {
  section: EditableSection;
  labels: QueryIntentLabels;
};

function cloneLabels(labels: QueryIntentLabels): QueryIntentLabels {
  return {
    query_title: labels.query_title,
    query_objects: [...labels.query_objects],
    query_type: labels.query_type,
    business_metrics: [...labels.business_metrics],
    analysis_dimensions: [...labels.analysis_dimensions],
    filters: {
      conditions: [...labels.filters.conditions],
      time: { ...labels.filters.time },
      sort_by: [...labels.filters.sort_by],
      limit: labels.filters.limit,
    },
    presentation: {
      fields: [...labels.presentation.fields],
      result_formats: [...labels.presentation.result_formats],
    },
  };
}

function normalizeStringList(values: string[]): string[] {
  return values
    .map((value) => value.trim())
    .filter((value) => value.length > 0);
}

function normalizeOptionalText(value: string | null): string | null {
  if (value === null) return null;
  const trimmed = value.trim();
  return trimmed.length > 0 ? trimmed : null;
}

function normalizeLabels(labels: QueryIntentLabels): QueryIntentLabels {
  return {
    query_title: labels.query_title.trim(),
    query_objects: normalizeStringList(labels.query_objects),
    query_type: labels.query_type,
    business_metrics: normalizeStringList(labels.business_metrics),
    analysis_dimensions: normalizeStringList(labels.analysis_dimensions),
    filters: {
      conditions: normalizeStringList(labels.filters.conditions),
      time: {
        start_date: labels.filters.time.start_date,
        end_date: labels.filters.time.end_date,
        time_basis: normalizeOptionalText(labels.filters.time.time_basis),
        granularity: labels.filters.time.granularity,
      },
      sort_by: normalizeStringList(labels.filters.sort_by),
      limit: labels.filters.limit,
    },
    presentation: {
      fields: normalizeStringList(labels.presentation.fields),
      result_formats: [...labels.presentation.result_formats],
    },
  };
}

function areLabelsEqual(
  left: QueryIntentLabels,
  right: QueryIntentLabels,
): boolean {
  return JSON.stringify(left) === JSON.stringify(right);
}

function LabelPanel({
  icon: Icon,
  title,
  action,
  children,
}: {
  icon: LucideIcon;
  title: string;
  action?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="bg-background/60 flex min-w-0 gap-3 rounded-lg border p-3">
      <div className="bg-secondary text-foreground flex size-9 shrink-0 items-center justify-center rounded-lg">
        <Icon className="size-4" aria-hidden="true" />
      </div>
      <div className="min-w-0 flex-1 space-y-2">
        <div className="flex min-w-0 items-start justify-between gap-2">
          <h3 className="text-sm font-medium">{title}</h3>
          {action}
        </div>
        {children}
      </div>
    </section>
  );
}

function EditButton({
  label,
  disabled,
  onClick,
}: {
  label: string;
  disabled: boolean;
  onClick: () => void;
}) {
  return (
    <Button
      aria-label={label}
      className="text-muted-foreground hover:text-foreground -mt-1 -mr-1 size-8 shrink-0"
      disabled={disabled}
      size="icon-sm"
      type="button"
      variant="ghost"
      onClick={onClick}
    >
      <PencilIcon className="size-3.5" aria-hidden="true" />
    </Button>
  );
}

function SectionEditor({
  children,
  saveLabel,
  cancelLabel,
  disabled,
  onSave,
  onCancel,
}: {
  children: ReactNode;
  saveLabel: string;
  cancelLabel: string;
  disabled: boolean;
  onSave: () => void;
  onCancel: () => void;
}) {
  return (
    <div className="space-y-2">
      {children}
      <div className="flex flex-wrap justify-end gap-2">
        <Button
          disabled={disabled}
          size="sm"
          type="button"
          variant="ghost"
          onClick={onCancel}
        >
          {cancelLabel}
        </Button>
        <Button disabled={disabled} size="sm" type="button" onClick={onSave}>
          {saveLabel}
        </Button>
      </div>
    </div>
  );
}

function EditorField({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <div className="min-w-0 space-y-1.5">
      <div className="text-muted-foreground text-sm">{label}</div>
      {children}
    </div>
  );
}

function ListInput({
  label,
  values,
  disabled,
  onChange,
}: {
  label: string;
  values: string[];
  disabled: boolean;
  onChange: (values: string[]) => void;
}) {
  return (
    <Textarea
      aria-label={label}
      className="min-h-20 resize-y text-sm"
      disabled={disabled}
      value={values.join("\n")}
      onChange={(event) => onChange(event.target.value.split("\n"))}
    />
  );
}

function EnumSelect({
  label,
  value,
  options,
  optionLabels,
  notSpecified,
  disabled,
  onChange,
}: {
  label: string;
  value: string | null;
  options: readonly string[];
  optionLabels?: Record<string, string>;
  notSpecified: string;
  disabled: boolean;
  onChange: (value: string | null) => void;
}) {
  return (
    <Select
      disabled={disabled}
      value={value ?? UNSET_OPTION}
      onValueChange={(next) => onChange(next === UNSET_OPTION ? null : next)}
    >
      <SelectTrigger aria-label={label} className="w-full">
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        <SelectItem value={UNSET_OPTION}>{notSpecified}</SelectItem>
        {options.map((option) => (
          <SelectItem key={option} value={option}>
            {optionLabels?.[option] ?? option}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

function ResultFormatPicker({
  label,
  values,
  formatLabels,
  disabled,
  onChange,
}: {
  label: string;
  values: QueryIntentLabels["presentation"]["result_formats"];
  formatLabels: Record<string, string>;
  disabled: boolean;
  onChange: (
    values: QueryIntentLabels["presentation"]["result_formats"],
  ) => void;
}) {
  return (
    <div className="flex flex-wrap gap-2" role="group" aria-label={label}>
      {RESULT_FORMATS.map((format) => {
        const selected = values.includes(format);
        return (
          <Button
            key={format}
            aria-pressed={selected}
            disabled={disabled}
            size="sm"
            type="button"
            variant={selected ? "secondary" : "outline"}
            onClick={() =>
              onChange(
                selected
                  ? values.filter((entry) => entry !== format)
                  : [...values, format],
              )
            }
          >
            {formatLabels[format] ?? format}
          </Button>
        );
      })}
    </div>
  );
}

function LabelValues({ values, empty }: { values: string[]; empty: string }) {
  if (values.length === 0) {
    return <span className="text-muted-foreground text-sm">{empty}</span>;
  }
  return (
    <div className="flex min-w-0 flex-wrap gap-1.5">
      {values.map((value, index) => (
        <Badge
          key={`${index}:${value}`}
          variant="secondary"
          className="max-w-full min-w-0 rounded-md px-2 py-1 text-sm font-normal [overflow-wrap:anywhere] whitespace-normal"
        >
          {value}
        </Badge>
      ))}
    </div>
  );
}

function LabelDetail({
  title,
  values,
  empty,
  className,
}: {
  title: string;
  values: string[];
  empty: string;
  className?: string;
}) {
  return (
    <div className={cn("min-w-0 space-y-1.5", className)}>
      <dt className="text-muted-foreground text-sm">{title}</dt>
      <dd className="min-w-0">
        <LabelValues values={values} empty={empty} />
      </dd>
    </div>
  );
}

function timeRangeText(
  time: QueryIntentLabels["filters"]["time"],
  copy: Translations["queryIntent"],
): string | null {
  if (time.start_date && time.end_date) {
    return copy.dateRange(time.start_date, time.end_date);
  }
  if (time.start_date) return copy.fromDate(time.start_date);
  if (time.end_date) return copy.untilDate(time.end_date);
  return null;
}

/** Render current intent labels, while keeping historical flat labels readable. */
export function QueryIntentCard({
  artifact,
  disabled = false,
  onSubmitRevision,
}: {
  artifact: QueryIntentArtifact;
  disabled?: boolean;
  onSubmitRevision?: (text: string) => boolean | Promise<boolean>;
}) {
  const { t } = useI18n();
  const copy = t.queryIntent;
  const structuredLabels = Array.isArray(artifact.labels)
    ? null
    : artifact.labels;
  const flatLabels = Array.isArray(artifact.labels) ? artifact.labels : null;
  const labelsKey = structuredLabels ? JSON.stringify(structuredLabels) : "";
  const latestLabelsRef = useRef(structuredLabels);
  latestLabelsRef.current = structuredLabels;
  const [draftLabels, setDraftLabels] = useState<QueryIntentLabels | null>(
    () => (structuredLabels ? cloneLabels(structuredLabels) : null),
  );
  const [editing, setEditing] = useState<EditingState | null>(null);
  const [pending, setPending] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const labels = latestLabelsRef.current;
    setDraftLabels(labels ? cloneLabels(labels) : null);
    setEditing(null);
    setPending(false);
    setSubmitted(false);
    setError(null);
  }, [labelsKey]);

  const interactionsDisabled = disabled || pending || submitted;
  const canEdit = Boolean(
    structuredLabels && onSubmitRevision && !interactionsDisabled,
  );
  const hasChanges = Boolean(
    structuredLabels &&
    draftLabels &&
    !areLabelsEqual(structuredLabels, draftLabels),
  );
  const currentLabels = draftLabels ?? structuredLabels;
  const waitingForConfirmation = artifact.next_step === "stop";

  const startEditing = (section: EditableSection) => {
    if (!draftLabels || !canEdit) return;
    setError(null);
    setEditing({ section, labels: cloneLabels(draftLabels) });
  };

  const updateEditing = (
    updater: (labels: QueryIntentLabels) => QueryIntentLabels,
  ) => {
    setEditing((current) =>
      current ? { ...current, labels: updater(current.labels) } : current,
    );
  };

  const saveEditing = () => {
    if (!editing) return;
    setDraftLabels(normalizeLabels(editing.labels));
    setEditing(null);
  };

  const submitRevision = async () => {
    if (
      !structuredLabels ||
      !draftLabels ||
      !onSubmitRevision ||
      pending ||
      submitted ||
      areLabelsEqual(structuredLabels, draftLabels)
    ) {
      return;
    }
    setPending(true);
    setError(null);
    try {
      const sent = await onSubmitRevision(
        buildIntentRevisionRequest(structuredLabels, draftLabels),
      );
      if (sent === false) {
        setError(copy.submitFailed);
      } else {
        setEditing(null);
        setSubmitted(true);
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : copy.submitFailed);
    } finally {
      setPending(false);
    }
  };

  const editAction = (section: EditableSection, title: string) => {
    if (!structuredLabels || !onSubmitRevision) return undefined;
    return (
      <EditButton
        disabled={!canEdit || Boolean(editing)}
        label={`${copy.edit} ${title}`}
        onClick={() => startEditing(section)}
      />
    );
  };

  return (
    <section
      className="bg-card text-card-foreground @container w-full min-w-0 space-y-4 rounded-lg border p-4"
      data-testid="query-intent-card"
      aria-label={copy.title}
    >
      <div className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex min-w-0 items-center gap-2">
            <CheckCircle2Icon className="size-5 shrink-0" aria-hidden="true" />
            <h2 className="text-sm font-medium">{copy.title}</h2>
          </div>
          <Badge
            variant={waitingForConfirmation ? "secondary" : "outline"}
            className="max-w-full whitespace-normal"
          >
            {waitingForConfirmation ? (
              <ShieldQuestionIcon
                className="size-3 shrink-0"
                aria-hidden="true"
              />
            ) : (
              <ZapIcon className="size-3 shrink-0" aria-hidden="true" />
            )}
            {waitingForConfirmation
              ? copy.waitingForConfirmation
              : copy.autoContinue}
          </Badge>
        </div>
        <p className="text-muted-foreground text-sm [overflow-wrap:anywhere]">
          {artifact.summary ?? copy.description}
        </p>
      </div>

      {structuredLabels && currentLabels ? (
        <div className="space-y-3">
          <div className="grid min-w-0 gap-3 @xl:grid-cols-3">
            <LabelPanel
              icon={TargetIcon}
              title={copy.queryTitle}
              action={
                editing?.section === "query_title"
                  ? undefined
                  : editAction("query_title", copy.queryTitle)
              }
            >
              {editing?.section === "query_title" ? (
                <SectionEditor
                  cancelLabel={copy.cancel}
                  disabled={interactionsDisabled}
                  saveLabel={copy.save}
                  onCancel={() => setEditing(null)}
                  onSave={saveEditing}
                >
                  <Input
                    aria-label={copy.queryTitle}
                    disabled={interactionsDisabled}
                    value={editing.labels.query_title}
                    onChange={(event) =>
                      updateEditing((labels) => ({
                        ...labels,
                        query_title: event.target.value,
                      }))
                    }
                  />
                </SectionEditor>
              ) : (
                <p className="text-sm font-medium [overflow-wrap:anywhere]">
                  {currentLabels.query_title}
                </p>
              )}
            </LabelPanel>

            <LabelPanel
              icon={UsersIcon}
              title={copy.queryObjects}
              action={
                editing?.section === "query_objects"
                  ? undefined
                  : editAction("query_objects", copy.queryObjects)
              }
            >
              {editing?.section === "query_objects" ? (
                <SectionEditor
                  cancelLabel={copy.cancel}
                  disabled={interactionsDisabled}
                  saveLabel={copy.save}
                  onCancel={() => setEditing(null)}
                  onSave={saveEditing}
                >
                  <ListInput
                    disabled={interactionsDisabled}
                    label={copy.queryObjects}
                    values={editing.labels.query_objects}
                    onChange={(values) =>
                      updateEditing((labels) => ({
                        ...labels,
                        query_objects: values,
                      }))
                    }
                  />
                </SectionEditor>
              ) : (
                <LabelValues
                  values={currentLabels.query_objects}
                  empty={copy.notSpecified}
                />
              )}
            </LabelPanel>

            <LabelPanel
              icon={BoxIcon}
              title={copy.queryType}
              action={
                editing?.section === "query_type"
                  ? undefined
                  : editAction("query_type", copy.queryType)
              }
            >
              {editing?.section === "query_type" ? (
                <SectionEditor
                  cancelLabel={copy.cancel}
                  disabled={interactionsDisabled}
                  saveLabel={copy.save}
                  onCancel={() => setEditing(null)}
                  onSave={saveEditing}
                >
                  <EnumSelect
                    disabled={interactionsDisabled}
                    label={copy.queryType}
                    notSpecified={copy.notSpecified}
                    optionLabels={copy.queryTypes}
                    options={QUERY_TYPES}
                    value={editing.labels.query_type}
                    onChange={(value) =>
                      updateEditing((labels) => ({
                        ...labels,
                        query_type: value as QueryIntentLabels["query_type"],
                      }))
                    }
                  />
                </SectionEditor>
              ) : (
                <LabelValues
                  values={
                    currentLabels.query_type
                      ? [
                          copy.queryTypes[currentLabels.query_type] ??
                            currentLabels.query_type,
                        ]
                      : []
                  }
                  empty={copy.notSpecified}
                />
              )}
            </LabelPanel>
          </div>

          <div className="grid min-w-0 gap-3 @xl:grid-cols-2">
            <LabelPanel
              icon={SigmaIcon}
              title={copy.businessMetrics}
              action={
                editing?.section === "business_metrics"
                  ? undefined
                  : editAction("business_metrics", copy.businessMetrics)
              }
            >
              {editing?.section === "business_metrics" ? (
                <SectionEditor
                  cancelLabel={copy.cancel}
                  disabled={interactionsDisabled}
                  saveLabel={copy.save}
                  onCancel={() => setEditing(null)}
                  onSave={saveEditing}
                >
                  <ListInput
                    disabled={interactionsDisabled}
                    label={copy.businessMetrics}
                    values={editing.labels.business_metrics}
                    onChange={(values) =>
                      updateEditing((labels) => ({
                        ...labels,
                        business_metrics: values,
                      }))
                    }
                  />
                </SectionEditor>
              ) : (
                <LabelValues
                  values={currentLabels.business_metrics}
                  empty={copy.notSpecified}
                />
              )}
            </LabelPanel>

            <LabelPanel
              icon={LayersIcon}
              title={copy.analysisDimensions}
              action={
                editing?.section === "analysis_dimensions"
                  ? undefined
                  : editAction("analysis_dimensions", copy.analysisDimensions)
              }
            >
              {editing?.section === "analysis_dimensions" ? (
                <SectionEditor
                  cancelLabel={copy.cancel}
                  disabled={interactionsDisabled}
                  saveLabel={copy.save}
                  onCancel={() => setEditing(null)}
                  onSave={saveEditing}
                >
                  <ListInput
                    disabled={interactionsDisabled}
                    label={copy.analysisDimensions}
                    values={editing.labels.analysis_dimensions}
                    onChange={(values) =>
                      updateEditing((labels) => ({
                        ...labels,
                        analysis_dimensions: values,
                      }))
                    }
                  />
                </SectionEditor>
              ) : (
                <LabelValues
                  values={currentLabels.analysis_dimensions}
                  empty={copy.notSpecified}
                />
              )}
            </LabelPanel>
          </div>

          <LabelPanel
            icon={FilterIcon}
            title={copy.filters}
            action={
              editing?.section === "filters"
                ? undefined
                : editAction("filters", copy.filters)
            }
          >
            {editing?.section === "filters" ? (
              <SectionEditor
                cancelLabel={copy.cancel}
                disabled={interactionsDisabled}
                saveLabel={copy.save}
                onCancel={() => setEditing(null)}
                onSave={saveEditing}
              >
                <div className="grid min-w-0 gap-3 @xl:grid-cols-2">
                  <EditorField label={copy.conditions}>
                    <ListInput
                      disabled={interactionsDisabled}
                      label={copy.conditions}
                      values={editing.labels.filters.conditions}
                      onChange={(values) =>
                        updateEditing((labels) => ({
                          ...labels,
                          filters: { ...labels.filters, conditions: values },
                        }))
                      }
                    />
                  </EditorField>
                  <EditorField label={copy.startDate}>
                    <Input
                      aria-label={copy.startDate}
                      disabled={interactionsDisabled}
                      type="date"
                      value={editing.labels.filters.time.start_date ?? ""}
                      onChange={(event) =>
                        updateEditing((labels) => ({
                          ...labels,
                          filters: {
                            ...labels.filters,
                            time: {
                              ...labels.filters.time,
                              start_date: event.target.value || null,
                            },
                          },
                        }))
                      }
                    />
                  </EditorField>
                  <EditorField label={copy.endDate}>
                    <Input
                      aria-label={copy.endDate}
                      disabled={interactionsDisabled}
                      type="date"
                      value={editing.labels.filters.time.end_date ?? ""}
                      onChange={(event) =>
                        updateEditing((labels) => ({
                          ...labels,
                          filters: {
                            ...labels.filters,
                            time: {
                              ...labels.filters.time,
                              end_date: event.target.value || null,
                            },
                          },
                        }))
                      }
                    />
                  </EditorField>
                  <EditorField label={copy.timeBasis}>
                    <Input
                      aria-label={copy.timeBasis}
                      disabled={interactionsDisabled}
                      value={editing.labels.filters.time.time_basis ?? ""}
                      onChange={(event) =>
                        updateEditing((labels) => ({
                          ...labels,
                          filters: {
                            ...labels.filters,
                            time: {
                              ...labels.filters.time,
                              time_basis: event.target.value || null,
                            },
                          },
                        }))
                      }
                    />
                  </EditorField>
                  <EditorField label={copy.granularity}>
                    <EnumSelect
                      disabled={interactionsDisabled}
                      label={copy.granularity}
                      notSpecified={copy.notSpecified}
                      optionLabels={copy.timeGranularities}
                      options={TIME_GRANULARITIES}
                      value={editing.labels.filters.time.granularity}
                      onChange={(value) =>
                        updateEditing((labels) => ({
                          ...labels,
                          filters: {
                            ...labels.filters,
                            time: {
                              ...labels.filters.time,
                              granularity:
                                value as QueryIntentLabels["filters"]["time"]["granularity"],
                            },
                          },
                        }))
                      }
                    />
                  </EditorField>
                  <EditorField label={copy.sortBy}>
                    <ListInput
                      disabled={interactionsDisabled}
                      label={copy.sortBy}
                      values={editing.labels.filters.sort_by}
                      onChange={(values) =>
                        updateEditing((labels) => ({
                          ...labels,
                          filters: { ...labels.filters, sort_by: values },
                        }))
                      }
                    />
                  </EditorField>
                  <EditorField label={copy.limit}>
                    <Input
                      aria-label={copy.limit}
                      disabled={interactionsDisabled}
                      min={1}
                      step={1}
                      type="number"
                      value={editing.labels.filters.limit ?? ""}
                      onChange={(event) => {
                        const raw = event.target.value;
                        const parsed = Number.parseInt(raw, 10);
                        updateEditing((labels) => ({
                          ...labels,
                          filters: {
                            ...labels.filters,
                            limit:
                              raw !== "" &&
                              Number.isSafeInteger(parsed) &&
                              parsed >= 1
                                ? parsed
                                : null,
                          },
                        }));
                      }}
                    />
                  </EditorField>
                </div>
              </SectionEditor>
            ) : (
              <dl className="grid min-w-0 gap-3 @xl:grid-cols-2">
                <LabelDetail
                  className="@xl:col-span-2"
                  title={copy.conditions}
                  values={currentLabels.filters.conditions}
                  empty={copy.notSpecified}
                />
                <LabelDetail
                  title={copy.timeRange}
                  values={[
                    timeRangeText(currentLabels.filters.time, copy) ?? "",
                  ].filter(Boolean)}
                  empty={copy.notSpecified}
                />
                <LabelDetail
                  title={copy.timeBasis}
                  values={
                    currentLabels.filters.time.time_basis
                      ? [currentLabels.filters.time.time_basis]
                      : []
                  }
                  empty={copy.notSpecified}
                />
                <LabelDetail
                  title={copy.granularity}
                  values={
                    currentLabels.filters.time.granularity
                      ? [
                          copy.timeGranularities[
                            currentLabels.filters.time.granularity
                          ] ?? currentLabels.filters.time.granularity,
                        ]
                      : []
                  }
                  empty={copy.notSpecified}
                />
                <LabelDetail
                  title={copy.sortingAndLimit}
                  values={[
                    ...currentLabels.filters.sort_by,
                    ...(currentLabels.filters.limit === null
                      ? []
                      : [copy.limitCount(currentLabels.filters.limit)]),
                  ]}
                  empty={copy.notSpecified}
                />
              </dl>
            )}
          </LabelPanel>

          <LabelPanel
            icon={PanelsTopLeftIcon}
            title={copy.presentation}
            action={
              editing?.section === "presentation"
                ? undefined
                : editAction("presentation", copy.presentation)
            }
          >
            {editing?.section === "presentation" ? (
              <SectionEditor
                cancelLabel={copy.cancel}
                disabled={interactionsDisabled}
                saveLabel={copy.save}
                onCancel={() => setEditing(null)}
                onSave={saveEditing}
              >
                <div className="space-y-3">
                  <EditorField label={copy.fields}>
                    <ListInput
                      disabled={interactionsDisabled}
                      label={copy.fields}
                      values={editing.labels.presentation.fields}
                      onChange={(values) =>
                        updateEditing((labels) => ({
                          ...labels,
                          presentation: {
                            ...labels.presentation,
                            fields: values,
                          },
                        }))
                      }
                    />
                  </EditorField>
                  <EditorField label={copy.resultFormats}>
                    <ResultFormatPicker
                      disabled={interactionsDisabled}
                      formatLabels={copy.formats}
                      label={copy.resultFormats}
                      values={editing.labels.presentation.result_formats}
                      onChange={(values) =>
                        updateEditing((labels) => ({
                          ...labels,
                          presentation: {
                            ...labels.presentation,
                            result_formats: values,
                          },
                        }))
                      }
                    />
                  </EditorField>
                </div>
              </SectionEditor>
            ) : (
              <dl className="grid min-w-0 gap-3 @xl:grid-cols-2">
                <LabelDetail
                  title={copy.fields}
                  values={currentLabels.presentation.fields}
                  empty={copy.notSpecified}
                />
                <LabelDetail
                  title={copy.resultFormats}
                  values={currentLabels.presentation.result_formats.map(
                    (format) => copy.formats[format] ?? format,
                  )}
                  empty={copy.notSpecified}
                />
              </dl>
            )}
          </LabelPanel>
        </div>
      ) : flatLabels ? (
        <div className="space-y-3">
          <p className="text-sm font-medium [overflow-wrap:anywhere]">
            {Object.hasOwn(copy.legacyIntents, artifact.intent)
              ? copy.legacyIntents[artifact.intent]
              : artifact.intent}
          </p>
          <div className="flex flex-wrap gap-2">
            {flatLabels.map((label, index) => (
              <Badge
                key={`${index}:${label.label}:${label.value}`}
                variant="outline"
                className="max-w-full px-2.5 py-1 text-sm font-normal [overflow-wrap:anywhere] whitespace-normal"
              >
                {label.label}: {label.value}
                <span className="text-muted-foreground ml-1">
                  ({copy.sources[label.source]})
                </span>
              </Badge>
            ))}
          </div>
        </div>
      ) : null}

      <div className="text-muted-foreground space-y-2 border-t pt-3 text-sm">
        {artifact.evidence.length > 0 ? (
          <p>{copy.evidenceCount(artifact.evidence.length)}</p>
        ) : null}
        <p className="flex items-start gap-2">
          <InfoIcon className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          {copy.adjustHint}
        </p>
      </div>

      {hasChanges && !submitted ? (
        <div className="flex min-h-9 flex-wrap items-center justify-between gap-2">
          {error ? (
            <p className="text-destructive text-sm" role="alert">
              {error}
            </p>
          ) : (
            <span />
          )}
          <Button
            disabled={pending || disabled}
            type="button"
            onClick={() => void submitRevision()}
          >
            {pending ? <Loader2Icon className="size-4 animate-spin" /> : null}
            {pending ? copy.submitting : copy.submitChanges}
          </Button>
        </div>
      ) : null}
    </section>
  );
}
