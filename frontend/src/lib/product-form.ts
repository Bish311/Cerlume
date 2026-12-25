import type { Product, ProductPatch } from '../api/types'
import { formatPriceInput, parsePriceCents } from './format'

const COUNT = /^\d+$/
const MAX_INT4 = 2_147_483_647

export interface FormValues {
  title: string
  brand: string
  price: string
  inventory: string
  details: string
  description: string
}

export const EMPTY_VALUES: FormValues = {
  title: '',
  brand: '',
  price: '',
  inventory: '',
  details: '',
  description: '',
}

export function valuesFromProduct(product: Product): FormValues {
  return {
    title: product.title,
    brand: product.brand ?? '',
    price: formatPriceInput(product.price_cents),
    inventory: String(product.inventory_count),
    details: product.details ?? '',
    description: product.description ?? '',
  }
}

function parseCount(text: string): number | null {
  const trimmed = text.trim()
  return COUNT.test(trimmed) ? Number(trimmed) : null
}

export function validateValues(values: FormValues): string | null {
  if (!values.title.trim()) {
    return 'Enter a title'
  }
  const price = parsePriceCents(values.price)
  if (price === null) {
    return 'Enter a price like 129.00'
  }
  if (price > MAX_INT4) {
    return 'Price is too large'
  }
  const stock = parseCount(values.inventory)
  if (stock === null) {
    return 'Enter the stock as a whole number'
  }
  if (stock > MAX_INT4) {
    return 'Stock is too large'
  }
  return null
}

function changedText(next: string, current: string | null): string | undefined {
  const trimmed = next.trim()
  return trimmed === (current ?? '') ? undefined : trimmed
}

export function buildPatch(product: Product, values: FormValues): ProductPatch {
  const patch: ProductPatch = {}
  const price = parsePriceCents(values.price)
  const inventory = parseCount(values.inventory)
  const text = {
    title: changedText(values.title, product.title),
    brand: changedText(values.brand, product.brand),
    details: changedText(values.details, product.details),
    description: changedText(values.description, product.description),
  }
  if (text.title !== undefined) patch.title = text.title
  if (text.brand !== undefined) patch.brand = text.brand
  if (text.details !== undefined) patch.details = text.details
  if (text.description !== undefined) patch.description = text.description
  if (price !== null && price !== product.price_cents) patch.price_cents = price
  if (inventory !== null && inventory !== product.inventory_count) patch.inventory_count = inventory
  return patch
}

export function uploadFormData(values: FormValues, image: File): FormData {
  const form = new FormData()
  form.set('title', values.title.trim())
  if (values.brand.trim()) {
    form.set('brand', values.brand.trim())
  }
  form.set('price_cents', String(parsePriceCents(values.price)))
  form.set('inventory_count', String(parseCount(values.inventory)))
  form.set('image', image)
  return form
}
