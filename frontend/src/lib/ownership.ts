import type { Product } from '../api/types'

interface Actor {
  id: string
  app_metadata: Record<string, unknown>
}

export function canModify(user: Actor, product: Product): boolean {
  const role = user.app_metadata.role
  if (role === 'admin') {
    return true
  }
  return role === 'demo' && product.created_by === user.id
}
