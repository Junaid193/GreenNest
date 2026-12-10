import Button from './Button';

export default function EmptyState({
  icon: Icon,
  title,
  description,
  actionLabel,
  actionTo,
  onAction,
}) {
  return (
    <div className="mx-auto max-w-md rounded-3xl border border-[#252B23]/10 bg-white p-10 text-center shadow-[0_4px_20px_rgba(18,61,37,0.04)]">
      {Icon && (
        <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-full bg-[#F5F0E5] text-[#123D25]">
          <Icon className="h-6 w-6" />
        </div>
      )}
      <h2 className="font-display text-xl font-semibold text-[#252B23]">{title}</h2>
      {description && (
        <p className="mt-2 text-sm leading-relaxed text-[#77736A]">{description}</p>
      )}
      {actionLabel && (actionTo || onAction) && (
        <div className="mt-6">
          <Button to={actionTo || undefined} onClick={onAction} variant="primary" size="md">
            {actionLabel}
          </Button>
        </div>
      )}
    </div>
  );
}
