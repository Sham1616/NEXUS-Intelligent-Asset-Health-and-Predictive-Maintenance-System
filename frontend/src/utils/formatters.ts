export function formatDateTime(iso?: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '—';
  return d.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function formatDate(iso?: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
}

export function getHealthCategory(score?: number | null): 'Good' | 'Watch' | 'Critical' | 'Insufficient' {
  if (score === null || score === undefined) return 'Insufficient';
  if (score >= 80) return 'Good';
  if (score >= 50) return 'Watch';
  return 'Critical';
}

export function getHealthColor(score?: number | null): string {
  const cat = getHealthCategory(score);
  if (cat === 'Good') return '#16A34A';
  if (cat === 'Watch') return '#D97706';
  if (cat === 'Critical') return '#DC2626';
  return '#64748B';
}

export function formatRoleLabel(role: string): string {
  if (role === 'admin') return 'Administrator';
  if (role === 'maintenance_manager') return 'Maintenance Manager';
  if (role === 'technician') return 'Technician';
  return role;
}

export function formatSensorLabel(sensorType: string): string {
  return sensorType
    .split('_')
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(' ');
}
