# JSON-LD Template (Box 2)

Purpose: validated skeleton for the `<script type="application/ld+json">`
block. Fill every `[PLACEHOLDER]` from the JobRecord; delete every
conditional block whose guard fails. Rules: `jobposting_schema_rules.md`.

Title rule (three-tier strategy, `seo_geo_rules.md` 1a): `[JOB_TITLE verbatim]`
means character-for-character what the employer published - casing included.
`VISUAL MERCHANDISER (WINDOW DRESSER)` stays ALL CAPS with its parentheses in
the schema; the visible SEO/H1 title is optimized separately in Box 6. The
validator errors when the two strings diverge.

## 1. Location-based role (ON_SITE / HYBRID)

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "JobPosting",
  "title": "[JOB_TITLE verbatim]",
  "description": "[2-4 sentence plain-text role summary consistent with the visible post]",
  "identifier": {
    "@type": "PropertyValue",
    "name": "[COMPANY_NAME]",
    "value": "[SOURCE_JOB_ID or reference code, only if stated]"
  },
  "datePosted": "[DATE_POSTED as YYYY-MM-DD]",
  "validThrough": "[VALID_THROUGH_ISO - include this line ONLY when JobRecord.valid_through_iso is non-null]",
  "employmentType": "[EMPLOYMENT_TYPE e.g. FULL_TIME]",
  "hiringOrganization": {
    "@type": "Organization",
    "name": "[COMPANY_NAME]"
  },
  "jobLocation": {
    "@type": "Place",
    "address": {
      "@type": "PostalAddress",
      "addressLocality": "[LOCATION_CITY]",
      "addressCountry": "[ISO-3166 alpha-2 e.g. US, DE, IN]"
    }
  },
  "baseSalary": {
    "@type": "MonetaryAmount",
    "currency": "[SALARY_CURRENCY e.g. USD]",
    "value": {
      "@type": "QuantitativeValue",
      "minValue": "[SALARY_MIN - include only when stated]",
      "maxValue": "[SALARY_MAX - include only when stated]",
      "unitText": "[SALARY_UNIT: HOUR | DAY | WEEK | MONTH | YEAR]"
    }
  },
  "directApply": "[true|false - true when apply_url goes straight to the employer]",
  "url": "[APPLY_URL]"
}
</script>
```

Deletion guards:

- No deadline -> delete the whole `validThrough` line (and the comma before it).
- No salary -> delete the whole `baseSalary` object. Never emit `"minValue":
  null`.
- No reference code -> delete the whole `identifier` object.

## 2. Remote role (REMOTE)

Replace `jobLocation` with:

```json
"jobLocationType": "TELECOMMUTE",
"applicantLocationRequirements": {
  "@type": "Country",
  "name": "[COUNTRY or region restriction, only when the source states one]"
},
"jobLocation": {
  "@type": "Place",
  "address": {
    "@type": "PostalAddress",
    "addressLocality": "[LOCATION_CITY when known]",
    "addressCountry": "[LOCATION_COUNTRY alpha-2]"
  }
}
```

Keep `jobLocation` even for remote roles when a home city is known (Google
still accepts the pair).

## 3. Single-point salary (no range)

When the source states one figure, use `"value": { "@type":
"QuantitativeValue", "value": [SALARY_SINGLE], "unitText": "[UNIT]" }` and set
`JobRecord.salary_min = salary_max = SALARY_SINGLE` at extraction time, so the
validator's parity checks hold.

## 4. Escaping rules

1. JSON has no comments; a template that still contains `[PLACEHOLDER]` text
   will fail validation by design.
2. Escape `"` and `\` inside strings; use no line breaks inside `description`
   sentences (use `<p>`/`<br>` HTML when structure is needed).
3. No trailing commas. The most common parse failure.
4. Numbers unquoted: `"minValue": 128000`, never `"128000"`.

## 5. Output shape of Box 2

Box 2 = the complete `<script ...> ... </script>` block (one block, nothing
else). Full mode wraps validation around this exact shape; Lite mode: hand-check
against `manual_validation_checklist.md` items 7-9.
