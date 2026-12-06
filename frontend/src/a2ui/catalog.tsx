// The A2UI component catalog: the only components the office agent may compose (docs/product.md sections 5, 6).
// The contract is contracts/a2ui-catalog.json, generated from this file (npm run contracts); the backend's
// builders (backend/app/a2ui.py) are tested against it. White cards on the theme, shown inside the navy chat panel
// (outline buttons need outlineOnCard there). Agent-written text is shown as sent; labels go through t(), and a
// field or document the agent names by its key (property.area_m2, property_title) is shown translated.
// Never call .describe() on a CommonSchemas prop: web_core keeps the A2UI type reference in its description.
import { createComponentImplementation } from '@a2ui/react'
import { Catalog } from '@a2ui/web_core'
import { CommonSchemas } from '@a2ui/web_core/v1_0'
import { useTranslation } from 'react-i18next'
import { z } from 'zod'

import { SourceLine } from '@/a2ui/SourceLine'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'
import { outlineOnCard } from '@/lib/pill'

// A field the agent names by its key (property.area_m2) reads in the user's language.
function useLabel() {
  const { t } = useTranslation()
  return (label: string) => t(`fieldKeys.${label}`, { defaultValue: label })
}

export const CATALOG_ID = 'https://notarly.local/a2ui/catalog/v1.json'

const Source = z.object({
  document: z.string().describe('Document name, e.g. "Property title"'),
  documentId: z.number().int().optional().describe('Opens the document in the case workspace'),
  page: z.number().int().optional(),
  quote: z.string().optional().describe('The exact text the value was read from'),
})

export const Stack = createComponentImplementation(
  {
    name: 'Stack',
    schema: z.object({
      title: z.string().optional(),
      children: CommonSchemas.ChildList,
    }),
  },
  ({ props, buildChild }) => (
    <section className="flex flex-col gap-3">
      {props.title && <h3 className="font-medium">{props.title}</h3>}
      {props.children.map((child) =>
        typeof child === 'string' ? buildChild(child) : buildChild(child.id, child.basePath),
      )}
    </section>
  ),
)

export const SlotPicker = createComponentImplementation(
  {
    name: 'SlotPicker',
    schema: z.object({
      slots: z.array(z.string()).describe('Free slot start times, ISO 8601 with offset'),
      selected: CommonSchemas.DynamicString,
      onPick: CommonSchemas.Action,
    }),
  },
  ({ props }) => {
    const { t, i18n } = useTranslation()
    return (
      <Card size="sm">
        <CardHeader>
          <CardTitle>{t('a2ui.slotPicker.title')}</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-2">
          {props.slots.map((slot) => (
            <Button
              key={slot}
              size="sm"
              variant={props.selected === slot ? 'default' : 'outline'}
              className={props.selected === slot ? undefined : outlineOnCard}
              aria-pressed={props.selected === slot}
              onClick={() => props.setSelected(slot)}
            >
              {new Date(slot).toLocaleString(i18n.language, { dateStyle: 'medium', timeStyle: 'short' })}
            </Button>
          ))}
        </CardContent>
        <CardFooter>
          <Button size="sm" disabled={!props.selected} onClick={() => void props.onPick()}>
            {t('a2ui.slotPicker.book')}
          </Button>
        </CardFooter>
      </Card>
    )
  },
)

export const CaseField = createComponentImplementation(
  {
    name: 'CaseField',
    schema: z.object({
      label: z.string(),
      value: z.string(),
      status: z.enum(['unconfirmed', 'confirmed', 'out_of_date']),
      flag: z.enum(['conflict', 'needs_review', 'missing']).optional().describe('Why it is not clean'),
      sources: z.array(Source),
      onConfirm: CommonSchemas.Action,
    }),
  },
  ({ props }) => {
    const { t } = useTranslation()
    const label = useLabel()
    return (
      <Card size="sm">
        <CardHeader>
          <p className="text-xs text-muted-foreground">{label(props.label)}</p>
          <CardTitle className="flex flex-wrap items-center gap-2">
            {props.value}
            {props.flag && (
              <Badge variant={props.flag === 'conflict' ? 'destructive' : 'secondary'}>{t(`a2ui.flag.${props.flag}`)}</Badge>
            )}
          </CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-1">
          {props.sources.map((source, i) => (
            <SourceLine key={i} source={source} />
          ))}
        </CardContent>
        <CardFooter className="justify-between gap-2 border-t pt-3">
          <span className="text-xs text-muted-foreground">{t(`a2ui.fieldStatus.${props.status}`)}</span>
          {props.status !== 'confirmed' && (
            <Button size="sm" onClick={() => void props.onConfirm()}>
              {t('a2ui.caseField.confirm')}
            </Button>
          )}
        </CardFooter>
      </Card>
    )
  },
)

export const ConfirmCleanFields = createComponentImplementation(
  {
    name: 'ConfirmCleanFields',
    schema: z.object({
      count: z.number().int().describe('Fields with the same value in two documents and no conflict'),
      onConfirmAll: CommonSchemas.Action,
    }),
  },
  ({ props }) => {
    const { t } = useTranslation()
    return (
      <Card size="sm">
        <CardContent className="flex flex-wrap items-center justify-between gap-3">
          <p className="min-w-0 flex-1">{t('a2ui.confirmClean.text', { count: props.count })}</p>
          <Button size="sm" disabled={props.count === 0} onClick={() => void props.onConfirmAll()}>
            {t('a2ui.confirmClean.action')}
          </Button>
        </CardContent>
      </Card>
    )
  },
)

const Side = Source.extend({ value: z.string() })

export const ConflictComparison = createComponentImplementation(
  {
    name: 'ConflictComparison',
    schema: z.object({
      label: z.string(),
      left: Side,
      right: Side,
      onPickLeft: CommonSchemas.Action,
      onPickRight: CommonSchemas.Action,
      onRequestDocument: CommonSchemas.Action,
    }),
  },
  ({ props }) => {
    const { t } = useTranslation()
    const label = useLabel()
    const sides = [
      { side: props.left, pick: props.onPickLeft },
      { side: props.right, pick: props.onPickRight },
    ]
    return (
      <Card size="sm">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Badge variant="destructive">{t('a2ui.flag.conflict')}</Badge>
            {label(props.label)}
          </CardTitle>
        </CardHeader>
        <CardContent className="grid grid-cols-2 gap-3">
          {sides.map(({ side, pick }, i) => (
            <div key={i} className="flex flex-col items-start gap-1.5 rounded-lg bg-muted/60 p-2.5">
              <p className="text-lg font-semibold tabular-nums">{side.value}</p>
              <SourceLine source={side} />
              <Button size="sm" variant="outline" className={`mt-auto ${outlineOnCard}`} onClick={() => void pick()}>
                {t('a2ui.conflict.pick')}
              </Button>
            </div>
          ))}
        </CardContent>
        <CardFooter className="border-t pt-3">
          <Button size="sm" variant="outline" className={outlineOnCard} onClick={() => void props.onRequestDocument()}>
            {t('a2ui.conflict.request')}
          </Button>
        </CardFooter>
      </Card>
    )
  },
)

export const UploadRequest = createComponentImplementation(
  {
    name: 'UploadRequest',
    schema: z.object({
      document: z.string().describe('Which document, in the client’s words'),
      reason: z.string(),
      dueAt: z.string().optional().describe('ISO 8601 with offset'),
      onUpload: CommonSchemas.Action,
    }),
  },
  ({ props }) => {
    const { t, i18n } = useTranslation()
    return (
      <Card size="sm">
        <CardHeader>
          <CardTitle>
            {t('a2ui.upload.title', { document: t(`docTypes.${props.document}`, { defaultValue: props.document }) })}
          </CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-1">
          <p>{props.reason}</p>
          {props.dueAt && (
            <p className="text-xs text-muted-foreground">
              {t('a2ui.upload.due', { date: new Date(props.dueAt).toLocaleDateString(i18n.language) })}
            </p>
          )}
        </CardContent>
        <CardFooter>
          <Button size="sm" onClick={() => void props.onUpload()}>
            {t('a2ui.upload.action')}
          </Button>
        </CardFooter>
      </Card>
    )
  },
)

export const ApprovalCard = createComponentImplementation(
  {
    name: 'ApprovalCard',
    schema: z.object({
      summary: z.string().describe('What will happen, in one sentence, in the user’s language'),
      args: z.record(z.unknown()).describe('The tool call’s arguments, shown on request'),
      comment: CommonSchemas.DynamicString.optional(),
      onApprove: CommonSchemas.Action,
      onReject: CommonSchemas.Action,
    }),
  },
  ({ props }) => {
    const { t } = useTranslation()
    return (
      <Card size="sm">
        <CardHeader>
          <CardTitle>{t('a2ui.approval.title')}</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-2">
          <p>{props.summary}</p>
          <details>
            <summary className="text-muted-foreground cursor-pointer text-sm">{t('a2ui.approval.details')}</summary>
            <pre className="bg-muted overflow-x-auto rounded-md p-2 text-xs">{JSON.stringify(props.args, null, 2)}</pre>
          </details>
          {props.comment !== undefined && (
            <Input
              aria-label={t('a2ui.approval.comment')}
              placeholder={t('a2ui.approval.comment')}
              value={props.comment}
              onChange={(e) => props.setComment(e.target.value)}
            />
          )}
        </CardContent>
        <CardFooter className="gap-2">
          <Button size="sm" onClick={() => void props.onApprove()}>
            {t('a2ui.approval.approve')}
          </Button>
          <Button size="sm" variant="outline" className={outlineOnCard} onClick={() => void props.onReject()}>
            {t('a2ui.approval.reject')}
          </Button>
        </CardFooter>
      </Card>
    )
  },
)

export const notarlyCatalog = new Catalog(CATALOG_ID, '1.0', [
  Stack,
  SlotPicker,
  CaseField,
  ConfirmCleanFields,
  ConflictComparison,
  UploadRequest,
  ApprovalCard,
])
