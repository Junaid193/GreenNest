import { Link } from 'react-router-dom';

export default function EmptyState({ icon: Icon, title, description, actionLabel, actionTo }) {
  return (
    <div className="mx-auto max-w-md rounded-2xl border border-forest/10 bg-white/80 p-10 text-center shadow-sm">
      {Icon && (
        <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-full bg-cream-dark text-forest">
          <Icon className="h-6 w-6" />
        </div>
      )}
      <h2 className="text-xl font-semibold text-ink">{title}</h2>
      {description && <p className="mt-2 text-sm leading-relaxed text-muted">{description}</p>}
      {actionLabel && actionTo && (
        <Link
          to={actionTo}
          className="mt-6 inline-flex items-center justify-center rounded-full bg-forest px-6 py-2.5 text-sm font-medium text-cream transition hover:bg-forest-dark"
        >
          {actionLabel}
        </Link>
      )}
    </div>
  );
}
