export function normalizeSellerNotices(data) {
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.results)) return data.results;
  return [];
}

export function countUnreadNotices(notices) {
  return normalizeSellerNotices(notices).filter((notice) => notice && notice.is_read === false).length;
}

export function formatNoticeDate(value) {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  return date.toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
}

export function noticeTypeLabel(type) {
  const labels = {
    INFO: 'Information',
    WARNING: 'Warning',
    ACTION_REQUIRED: 'Action required',
  };
  return labels[type] || 'Notice';
}

export function noticeTypeClasses(type) {
  const base = 'inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold';
  const tones = {
    INFO: 'bg-sky-100 text-sky-900',
    WARNING: 'bg-amber-100 text-amber-900',
    ACTION_REQUIRED: 'bg-terracotta/15 text-terracotta-dark',
  };
  return `${base} ${tones[type] || 'bg-cream-dark text-ink'}`;
}

/**
 * Describe an admin notice delivery report without claiming inbox delivery.
 * Django email backends report acceptance, not that a message reached an inbox.
 */
export function describeNoticeDelivery(delivery) {
  if (!delivery || typeof delivery !== 'object') {
    return 'Notice recorded; delivery status unavailable.';
  }

  const recipient = delivery.recipient ? ` to ${delivery.recipient}` : '';
  switch (delivery.status) {
    case 'accepted':
      return `Notice recorded; email accepted for delivery${recipient}.`;
    case 'attempted':
    case 'zero_messages':
    case 'failed':
      return 'Notice recorded; email delivery could not be confirmed.';
    case 'error':
      return 'Notice recorded; email delivery failed.';
    case 'invalid_recipient':
      return 'Notice recorded; recipient email address is invalid.';
    case 'no_recipient':
    default:
      return 'Notice recorded (no valid email delivery channel configured).';
  }
}
