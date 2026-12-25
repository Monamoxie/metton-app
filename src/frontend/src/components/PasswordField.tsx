"use client";

import * as React from "react";
import { IconButton, InputAdornment, TextField, TextFieldProps } from "@mui/material";
import VisibilityIcon from "@mui/icons-material/Visibility";
import VisibilityOffIcon from "@mui/icons-material/VisibilityOff";

// A TextField for passwords with an eye button that toggles between masked and visible.
// Takes the same props as TextField (including react-hook-form's register()), and the
// ref, so it can replace `<TextField type="password" />` as it is.
const PasswordField = React.forwardRef<HTMLDivElement, TextFieldProps>(
  function PasswordField(props, ref) {
    const [visible, setVisible] = React.useState(false);
    const { slotProps, ...rest } = props;

    return (
      <TextField
        {...rest}
        ref={ref}
        type={visible ? "text" : "password"}
        slotProps={{
          ...slotProps,
          input: {
            ...(slotProps?.input as object),
            endAdornment: (
              <InputAdornment position="end">
                <IconButton
                  aria-label={visible ? "Hide password" : "Show password"}
                  onClick={() => setVisible((v) => !v)}
                  onMouseDown={(e) => e.preventDefault()}
                  edge="end"
                >
                  {visible ? <VisibilityOffIcon /> : <VisibilityIcon />}
                </IconButton>
              </InputAdornment>
            ),
          },
        }}
      />
    );
  }
);

export default PasswordField;
