import type { Calculation, Locale } from "./contracts";

type Labels = readonly [string, string];

const subtypeLabels: Record<string, Labels> = {
  base_salary: ["base pay", "基本薪資"],
  total_earnings: ["total earnings", "總收入"],
  overtime: ["overtime pay", "加班費"],
  bonus: ["bonus", "獎金"],
  accommodation_fee: ["accommodation fee", "住宿費"],
  food_fee: ["food fee", "伙食費"],
  combined_food_lodging: ["combined food and lodging", "餐宿合計"],
  regular_day_off: ["regular rest day", "例假休息"],
  paid_annual_leave: ["paid annual leave", "特別休假"],
};

const periodUnits: Record<string, Labels> = {
  day: ["day", "日"],
  week: ["week", "週"],
  month: ["month", "月"],
  year: ["year", "年"],
  contract: ["contract term", "契約期間"],
};

const enumLabels: Record<string, Labels> = {
  ...periodUnits,
  gross: ["before tax", "稅前"],
  net: ["after tax", "稅後"],
  base: ["base pay", "基本薪資"],
  total: ["total earnings", "總收入"],
  overtime: ["overtime pay", "加班費"],
  bonus: ["bonus", "獎金"],
  fee: ["fee", "費用"],
  fixed: ["fixed", "固定"],
  guaranteed: ["guaranteed", "保證"],
  guaranteed_min: ["guaranteed minimum", "保證下限"],
  possible_max: ["possible maximum", "可能上限"],
  conditional: ["conditional", "有條件"],
  estimate: ["estimate", "估算"],
  worker: ["worker", "勞工"],
  employer: ["employer", "雇主"],
  other: ["other", "其他"],
  salary_deduction: ["payroll deduction", "薪資扣款"],
  separate_payment: ["separate payment", "另行支付"],
  money: ["amount", "金額"],
  days: ["days", "日"],
  hours: ["hours", "小時"],
  service_month_start: ["starting service month", "起始在職月份"],
  service_month_end: ["last service month", "最後在職月份"],
  contract_duration: ["contract duration", "契約年限"],
  throughout_contract: ["throughout the contract", "適用整個契約期間"],
  probation: ["probation", "試用期"],
  attendance: ["attendance", "出勤"],
  overtime_guarantee: ["guaranteed overtime", "保證加班"],
  full_month: ["full month worked", "以整月工作計"],
  service_threshold: ["service threshold", "年資門檻"],
  contract_gross_base_monthly: ["contract monthly base pay before tax", "契約每月稅前基本薪資"],
  explicit_salary_deductions_only: ["listed payroll deductions only", "僅明列薪資扣款"],
  unknown: ["unknown", "未知"],
  unspecified: ["not stated", "未載明"],
};

function translate(labels: Record<string, Labels>, value: string, locale: Locale, fallback: Labels) {
  return (Object.hasOwn(labels, value) ? labels[value] : fallback)[locale === "en" ? 0 : 1];
}

export function enumLabel(value: string, locale: Locale) {
  return translate(enumLabels, value, locale, enumLabels.unspecified);
}

export function subtypeLabel(value: string, locale: Locale) {
  return translate(subtypeLabels, value, locale, enumLabels.unknown);
}

export function baselineSubtypeLabel(value: string, locale: Locale) {
  const label = /^[a-z0-9]+(?:_[a-z0-9]+)+$/iu.test(value) ? value.replaceAll("_", " ") : value;
  return translate(subtypeLabels, value, locale, value === "unknown" ? enumLabels.unknown : [label, label]);
}

function formatNumber(value: string) {
  const [whole, fraction] = value.split(".");
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return fraction === undefined ? grouped : `${grouped}.${fraction}`;
}

export function formatCalculation(calculation: Calculation, locale: Locale) {
  const unit = calculation.currency || (calculation.unit && calculation.unit !== "money" ? enumLabel(calculation.unit, locale) : "");
  const unitSpace = calculation.currency || locale === "en" ? "\u00a0" : "";
  const result = `${formatNumber(calculation.result)}${unit ? unitSpace + unit : ""}`;
  const operator = calculation.operation === "add" ? "+" :
    ["subtract", "specified_deductions", "minimum_shortfall"].includes(calculation.operation) ? "−" : null;
  if (!operator) return result;
  const operands = calculation.operands.map(formatNumber).join(` ${operator} `);
  return `${operands}${calculation.currency ? `\u00a0${calculation.currency}` : ""} = ${result}`;
}

type BasisGroup = { label: string; values: string[][] };

function record(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" ? value as Record<string, unknown> : {};
}

function formatClaim(item: unknown, locale: Locale) {
  const en = locale === "en";
  const claim = record(item);
  const quantity = record(claim.quantity);
  const currency = typeof claim.currency === "string" ? claim.currency : "";
  const singular = typeof quantity.value === "string" && Number(quantity.value) === 1;
  const quantityUnit = typeof claim.unit === "string" && claim.unit !== "money"
    ? en && singular && /s$/.test(enumLabel(claim.unit, locale))
      ? enumLabel(claim.unit, locale).slice(0, -1)
      : enumLabel(claim.unit, locale)
    : "";
  const value = typeof quantity.value === "string"
    ? formatNumber(quantity.value)
    : typeof quantity.lower === "string" && typeof quantity.upper === "string"
      ? `${formatNumber(quantity.lower)}–${formatNumber(quantity.upper)}`
      : "";
  const parts: string[] = [];
  if (value) {
    const suffix = currency || quantityUnit;
    parts.push(suffix ? `${value}${currency || en ? "\u00a0" : ""}${suffix}` : value);
  } else if (typeof quantity.text === "string" && quantity.text) {
    parts.push(quantity.text);
  }
  const period = record(claim.period);
  if (typeof period.unit === "string") {
    const name = translate(periodUnits, period.unit, locale, enumLabels.unspecified);
    const count = typeof period.count === "string" ? period.count : "1";
    if (period.unit === "contract") parts.push(en ? "per contract term" : "按契約期間");
    else if (Object.hasOwn(periodUnits, period.unit)) {
      parts.push(en
        ? count === "1" ? `per ${name}` : `every ${count} ${name}s`
        : `每${count === "1" ? "" : count}${name}`);
    }
  }
  for (const field of ["modality", "tax_basis", "subtype", "pay_basis", "collection_method"] as const) {
    const value = claim[field];
    if (typeof value !== "string" || ["unknown", "unspecified"].includes(value)) continue;
    const label = field === "subtype" ? subtypeLabel(value, locale) : enumLabel(value, locale);
    if (!parts.includes(label)) parts.push(label);
  }
  if (claim.includes_overtime === false) parts.push(en ? "excluding overtime" : "不含加班");
  if (claim.includes_overtime === true) parts.push(en ? "including overtime" : "含加班");
  if (typeof claim.payer === "string" && claim.payer !== "unspecified")
    parts.push(`${en ? "Paid by " : "付款方為"}${enumLabel(claim.payer, locale)}`);
  if (typeof claim.recipient === "string" && claim.recipient !== "unspecified")
    parts.push(`${en ? "Paid to " : "收款方為"}${enumLabel(claim.recipient, locale)}`);
  return parts;
}

export function formatBasis(basis: Record<string, unknown>, locale: Locale): BasisGroup[] {
  const en = locale === "en";
  const sides = [
    { key: "advertisement", label: en ? "Recruitment" : "招募" },
    { key: "contract", label: en ? "Contract" : "契約" },
  ];
  const grouped = sides.map(({ key, label }) => {
    const claims = basis[key];
    return { label, values: Array.isArray(claims) ? claims.map((claim) => formatClaim(claim, locale)).filter((parts) => parts.length > 0) : [] };
  });
  if (grouped.some(({ values }) => values.length)) return grouped;

  // Older replay payloads can carry a single flat basis.
  const fields: Record<string, Labels> = {
    currency: ["Currency", "幣別"],
    period: ["Period", "期間"],
    modality: ["Amount type", "金額性質"],
    tax_basis: ["Tax basis", "稅基"],
    payer: ["Payer", "付款方"],
    recipient: ["Recipient", "收款方"],
    collection_method: ["Collection method", "收取方式"],
    conditions: ["Conditions", "條件"],
  };
  return Object.entries(fields).flatMap(([key, label]) => {
    const value = basis[key];
    if (typeof value !== "string" || !value) return [];
    return [{
      label: label[en ? 0 : 1],
      values: [[key === "currency" && /^[A-Z]{3}$/.test(value) ? value : enumLabel(value, locale)]],
    }];
  });
}
