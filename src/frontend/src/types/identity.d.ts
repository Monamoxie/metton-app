import {
  profileUpdateSchema,
  signInSchema,
  signupSchema,
  forgotPasswordSchema,
  passwordResetSchema,
  passwordUpdateSchema,
} from "@/schemas/identity-schemas";
import * as z from "zod";

export type SignupInputs = z.infer<ReturnType<typeof signupSchema>>;

export type SigninInputs = z.infer<ReturnType<typeof signInSchema>>;

export type ForgotPasswordInputs = z.infer<
  ReturnType<typeof forgotPasswordSchema>
>;

export type PasswordResetInput = z.infer<
  ReturnType<typeof passwordResetSchema>
>;

export type ProfileUpdateInputs = z.infer<
  ReturnType<typeof profileUpdateSchema>
>;

export type PasswordUpdateInputs = z.infer<
  ReturnType<typeof passwordUpdateSchema>
>;

export interface UserToken {
  token: string | null;
  expiry: Date | null;
}

export interface UserProfile {
  public_id: string;
  email: string;
  name: null | string;
  is_active: boolean;
  position: null | string;
  company: null | string;
  profile_summary: null | string;
  profile_photo: null | string;
  date_joined: Date;
  email_verified: boolean;
  thank_you_enabled?: boolean; // email guests a thank-you after each meeting
  thank_you_delay_minutes?: number; // 5 to 60
}

export interface UserProfileCardProps {
  user: UserProfile;
  base_url: string | null;
}