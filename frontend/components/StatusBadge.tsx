type Props = {
  value: string | boolean;
};

export function StatusBadge({ value }: Props) {
  const text = typeof value === "boolean" ? (value ? "acknowledged" : "active") : value;
  const normalized = text.toLowerCase();
  const className =
    normalized.includes("high") || normalized.includes("failed") || normalized.includes("active")
      ? "high"
      : normalized.includes("medium") || normalized.includes("processing")
        ? "medium"
        : normalized.includes("uploaded") || normalized.includes("info")
          ? "info"
          : "ok";

  return <span className={`badge ${className}`}>{text}</span>;
}
