import { Rating } from "@mui/material";

/** MUI's stars are amber by default; these follow the brand tokens. */
export default function Stars({ value }: { value: number }) {
  return (
    <Rating
      value={value}
      precision={0.5}
      readOnly
      size="small"
      sx={{ color: "var(--color-accent)" }}
    />
  );
}
