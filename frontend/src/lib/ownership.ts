import type { Product } from '../api/types'

interface Actor {
  app_metadata: Record<string, unknown>
}

export function canModify(user: Actor, product: Product): boolean {
  const role = user.app_metadata.role
  if (role === 'admin') {
    return true
  }
  return role === 'demo' && product.is_mine
}

export function hasRole(user: Actor): boolean {
  const role = user.app_metadata.role
  return role === 'admin' || role === 'demo'
}

export function isAdmin(user: Actor): boolean {
  return user.app_metadata.role === 'admin'
}

export function hasOwnPrivateProduct(products: Product[]): boolean {
  for (const product of products) {
    if (product.is_mine && product.visibility === 'private') {
      return true
    }
  }
  return false
}
