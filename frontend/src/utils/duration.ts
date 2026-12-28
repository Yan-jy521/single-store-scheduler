export function formatDuration(minutes: number): string {
  if (minutes < 60) {
    return `${minutes} 分钟`;
  }
  const hours = Math.floor(minutes / 60);
  const remainder = minutes % 60;
  return remainder > 0
    ? `${hours} 小时 ${remainder} 分钟`
    : `${hours} 小时`;
}

function parseClock(value: string): number | null {
  const match = /^(\d{2}):(\d{2})/.exec(value);
  if (!match) {
    return null;
  }
  const hours = Number(match[1]);
  const minutes = Number(match[2]);
  if (hours > 23 || minutes > 59) {
    return null;
  }
  return hours * 60 + minutes;
}

export function calculateShiftDuration(
  start: string,
  end: string,
  crossesMidnight: boolean,
): number | null {
  const startMinutes = parseClock(start);
  const endMinutes = parseClock(end);
  if (startMinutes === null || endMinutes === null) {
    return null;
  }
  if (crossesMidnight) {
    if (endMinutes >= startMinutes) {
      return null;
    }
    return 24 * 60 - startMinutes + endMinutes;
  }
  if (endMinutes <= startMinutes) {
    return null;
  }
  return endMinutes - startMinutes;
}
