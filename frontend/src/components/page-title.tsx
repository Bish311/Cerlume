export function PageTitle({ name }: { name?: string }) {
  return <title>{name ? `${name} - Cerlume` : 'Cerlume'}</title>
}
