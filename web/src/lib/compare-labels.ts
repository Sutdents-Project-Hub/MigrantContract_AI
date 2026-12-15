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
  per_meal: ["per meal", "每餐"],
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

export function formatResult(calculation: Calculation, locale: Locale) {
  const unit = locale === "en" && calculation.unit === "days" && Math.abs(Number(calculation.result)) === 1 ? "day" : calculation.currency || (calculation.unit && calculation.unit !== "money" ? enumLabel(calculation.unit, locale) : "");
  const unitSpace = calculation.currency || locale === "en" ? "\u00a0" : "";
  return `${formatNumber(calculation.result)}${unit ? unitSpace + unit : ""}`;
}

export function formatCalculation(calculation: Calculation, locale: Locale) {
  const result = formatResult(calculation, locale);
  const operator = calculation.operation === "add" ? "+" :
    ["subtract", "specified_deductions", "minimum_shortfall"].includes(calculation.operation) ? "−" : null;
  if (!operator) return result;
  const operands = calculation.operands.map(formatNumber).join(` ${operator} `);
  return `${operands}${calculation.currency ? `\u00a0${calculation.currency}` : ""} = ${result}`;
}

// These labels describe the supplied basis only. Never infer a missing value
// from the other document, or compute a comparison in the browser.
function conditionLabel(kind: string, value: string, locale: Locale) {
  const en = locale === "en";
  if (value === "true" && ["full_month", "throughout_contract"].includes(kind))
    return enumLabel(kind, locale);
  if (kind === "overtime_guarantee" && value === "not_guaranteed")
    return en ? "Overtime not guaranteed" : "不保證加班";
  if (kind === "attendance" && value === "required")
    return en ? "Attendance required" : "須符合出勤條件";
  if (/^\d+$/.test(value)) {
    if (kind === "service_month_start") return en ? "From month " + value : "第 " + value + " 個月起";
    if (kind === "service_month_end") return en ? "Through month " + value : "至第 " + value + " 個月止";
    if (kind === "service_threshold") return en ? value + " months of service" : "年資滿 " + value + " 個月";
  }
  return en ? "Check the original condition" : "條件待核對原文";
}

function record(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" ? value as Record<string, unknown> : {};
}

function formatClaim(item: unknown, locale: Locale) {
  const en = locale === "en";
  const claim = record(item);
  const quantity = record(claim.quantity);
  const period = record(claim.period);
  const label = (field: string) => {
    const value = claim[field];
    if (typeof value !== "string" || ["unknown", "unspecified"].includes(value)) return "";
    return field === "subtype" ? subtypeLabel(value, locale) : enumLabel(value, locale);
  };
  const number = (v: unknown) => typeof v === "string" ? formatNumber(v) : "";
  const low = number(quantity.lower);
  const high = number(quantity.upper);
  const bound = (inclusive: unknown, lower: boolean) => {
    if (inclusive === true) return lower ? "≥ " : "≤ ";
    if (inclusive === false) return lower ? "> " : "< ";
    return lower ? (en ? "Lower bound " : "下限 ") : (en ? "Upper bound " : "上限 ");
  };
  const amount = low && high ? bound(quantity.lower_inclusive, true) + low + " / " + bound(quantity.upper_inclusive, false) + high
    : low ? bound(quantity.lower_inclusive, true) + low
    : high ? bound(quantity.upper_inclusive, false) + high
    : number(quantity.value);
  const unit = claim.unit === "money" ? "" : label("unit");
  const suffix = en && amount === "1" ? unit.replace(/s$/, "") : unit;
  const value = amount ? [amount, suffix].filter(Boolean).join(en ? " " : "")
    : typeof quantity.text === "string" ? quantity.text : "";
  let frequency = "";
  if (period.unit === "contract") frequency = en ? "per contract term" : "按契約期間";
  else if (typeof period.unit === "string" && Object.hasOwn(periodUnits, period.unit) && period.count) {
    const name = enumLabel(period.unit, locale);
    frequency = en
      ? period.count === "1" ? "per " + name : "every " + period.count + " " + name + "s"
      : "每" + (period.count === "1" ? "" : period.count) + name;
  }
  const conditions = Array.isArray(claim.conditions) ? claim.conditions.map((item) => {
    const c = record(item);
    return conditionLabel(String(c.kind), String(c.value), locale);
  }) : [];
  return {
    subtype: label("subtype") || label("pay_basis"),
    value,
    currency: typeof claim.currency === "string" ? claim.currency : "",
    period: frequency,
    modality: label("modality"),
    tax_basis: label("tax_basis"),
    overtime: claim.includes_overtime === true ? (en ? "Included" : "含加班費")
      : claim.includes_overtime === false ? (en ? "Excluded" : "不含加班費") : "",
    payer: label("payer"),
    recipient: label("recipient"),
    collection_method: label("collection_method"),
    conditions: conditions.join(en ? "; " : "、"),
  };
}

type Facts = ReturnType<typeof formatClaim>;
const fields: Record<keyof Facts, Labels> = {
  subtype: ["Item", "項目"], value: ["Value", "數值"], currency: ["Currency", "幣別"],
  period: ["Period", "週期"], modality: ["Terms", "性質"], tax_basis: ["Tax", "稅別"],
  overtime: ["Overtime", "加班費"], payer: ["Paid by", "付款方"], recipient: ["Paid to", "收款方"],
  collection_method: ["Collection", "收取方式"], conditions: ["Conditions", "適用條件"],
};

export function formatBasis(basis: Record<string, unknown>, locale: Locale) {
  const read = (items: unknown) => Array.isArray(items) ? items.map((item) => formatClaim(item, locale)) : [];
  const ad = read(basis.advertisement);
  const contract = read(basis.contract);
  const keys = Object.keys(fields) as (keyof Facts)[];
  const rows = keys.flatMap(key => {
    const left = ad.map(c => c[key]);
    const right = contract.map(c => c[key]);
    return [...left, ...right].some(Boolean)
      ? [{ label: fields[key][locale === "en" ? 0 : 1], left, right }] : [];
  });
  // A flat legacy replay does not identify sides. Never assign it to either document.
  const legacy = rows.length ? [] : keys.flatMap(key => {
    const item = basis[key];
    if (typeof item !== "string" || !item) return [];
    const value = key === "currency" && /^[A-Z]{3}$/.test(item) ? item : enumLabel(item, locale);
    return [fields[key][locale === "en" ? 0 : 1] + " · " + value];
  });
  return { rows, legacy };
}
