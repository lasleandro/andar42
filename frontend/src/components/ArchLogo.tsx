/** The product's mark: two arches, the floor's doorway (the commercial proposal's logo). */
export default function ArchLogo({ size = 26 }: { size?: number }) {
  return <svg width={size} height={Math.round(size * 20 / 26)} viewBox="0 0 26 20" aria-hidden="true">
    <path d="M3 20V11a10 10 0 0 1 20 0v9" fill="none" stroke="var(--color-accent)" strokeWidth="3" />
    <path d="M8 20v-8a5 5 0 0 1 10 0v8" fill="none" stroke="var(--color-mint)" strokeWidth="3" />
  </svg>
}
