const BIGINT_MARKER = "__bigint__:";

/**
 * Serializes a value to JSON writing bigint values as plain JSON integers,
 * so seeds up to 2**64 - 1 keep full precision.
 */
export function stringifyWithBigInt(value: unknown): string {
  const json = JSON.stringify(value, (_key, item: unknown) =>
    typeof item === "bigint" ? `${BIGINT_MARKER}${item.toString()}` : item,
  );
  return json.replace(new RegExp(`"${BIGINT_MARKER}(\\d+)"`, "g"), "$1");
}
