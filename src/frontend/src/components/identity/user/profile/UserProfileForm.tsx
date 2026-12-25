"use client";

import React, { useState, useEffect } from "react";
import {
  Box,
  Button,
  Card,
  FormControl,
  FormControlLabel,
  FormLabel,
  Switch,
  TextField,
  Typography,
  Stack,
} from "@mui/material";
import { useForm, SubmitHandler } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { profileUpdateSchema } from "@/schemas/identity-schemas";
import { ProfileUpdateInputs, UserProfile } from "@/types/identity";
import ErrorDisplay from "@/components/ErrorDisplay";
import ButtonContent from "@/components/ButtonContent";
import { useTranslations } from "next-intl";
import * as UserService from "@/services/user-service";
import { SetStateProp } from "@/types/core";
import DeleteIcon from "@mui/icons-material/Delete";
import UploadIcon from "@mui/icons-material/CloudUpload";
import Tooltip from "@mui/material/Tooltip";
import SuccessDisplay from "@/components/SuccessDisplay";

export const THANK_YOU_MIN_MINUTES = 5;
export const THANK_YOU_MAX_MINUTES = 60;

export interface UserProfileFormProps {
  user: UserProfile;
  setUser: SetStateProp<UserProfile | null>;
}

export default function UserProfileForm({
  user,
  setUser,
}: UserProfileFormProps) {
  const t = useTranslations();

  const [responseErrors, setResponseErrors] = useState<{
    [key: string]: string[];
  }>({});
  const [processing, setProcessing] = useState(false);
  const [imagePreview, setImagePreview] = useState<string | null>(
    user.profile_photo
  );
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [removePhoto, setRemovePhoto] = useState(false);
  const [isFinished, setIsFinished] = useState(false);
  // The after-meeting thank-you email: on or off, and how many minutes after the meeting
  const [thankYou, setThankYou] = useState(user.thank_you_enabled ?? false);
  const [thankYouDelay, setThankYouDelay] = useState(
    String(user.thank_you_delay_minutes ?? 30)
  );
  const delayNumber = Number(thankYouDelay);
  const delayError =
    thankYouDelay.trim() === "" ||
    !Number.isInteger(delayNumber) ||
    delayNumber < THANK_YOU_MIN_MINUTES ||
    delayNumber > THANK_YOU_MAX_MINUTES
      ? `Enter a whole number from ${THANK_YOU_MIN_MINUTES} to ${THANK_YOU_MAX_MINUTES}`
      : "";

  const {
    register,
    handleSubmit,
    formState: { errors },
    setValue,
  } = useForm<ProfileUpdateInputs>({
    resolver: zodResolver(profileUpdateSchema(t)),
    defaultValues: {
      name: user.name || "",
      company: user.company || "",
      position: user.position || "",
      profile_summary: user.profile_summary || "",
    },
  });

  // Update image preview when a file is selected
  useEffect(() => {
    if (selectedFile) {
      const objectUrl = URL.createObjectURL(selectedFile);
      setImagePreview(objectUrl);
      setRemovePhoto(false);
      return () => URL.revokeObjectURL(objectUrl);
    }
  }, [selectedFile]);

  const onSubmit: SubmitHandler<ProfileUpdateInputs> = async (data) => {
    // A wait that is not valid only matters while the emails are on
    if (thankYou && delayError) return;
    const formData = new FormData();
    formData.append("name", data.name);
    formData.append("company", data.company || "");
    formData.append("position", data.position || "");
    formData.append("profile_summary", data.profile_summary || "");
    formData.append("thank_you_enabled", thankYou ? "true" : "false");
    formData.append(
      "thank_you_delay_minutes",
      String(delayError ? user.thank_you_delay_minutes ?? 30 : delayNumber)
    );
    if (selectedFile) formData.append("profile_photo", selectedFile);
    if (removePhoto) formData.append("remove_profile_photo", "true");

    try {
      setProcessing(true);

      const response = await UserService.updateProfile(formData);
      if (response.code === 200) {
        setUser(response.data);
        return setIsFinished(true);
      }

      return setResponseErrors(response.errors);
    } catch (error: any) {
      setResponseErrors({ error: error.message });
    } finally {
      setProcessing(false);
    }
  };

  return (
    <Card sx={{ p: 4 }}>
      {responseErrors && <ErrorDisplay errors={responseErrors} />}
      {isFinished && <SuccessDisplay title="Profile updated successfully!" />}
      
      <Typography component="h4" variant="h4" gutterBottom>
        Update Profile
      </Typography>
      <Box
        component="form"
        onSubmit={handleSubmit(onSubmit)}
        noValidate
        sx={{ mt: 2 }}
      >
        {/* Profile Photo */}
        <Box sx={{ display: "flex", alignItems: "center", mb: 3 }}>
          <Box
            component="img"
            src={imagePreview || "https://place-hold.it/300x500"}
            alt="Profile Preview"
            sx={{
              width: 80,
              height: 80,
              borderRadius: "50%",
              objectFit: "cover",
              mr: 2,
            }}
          />

          <Stack direction="row" spacing={2}>
            {/* Upload Button */}
            <Tooltip title="Upload Photo">
              <Button
                component="label"
                variant="outlined"
                startIcon={<UploadIcon />}
              >
                Upload
                <input
                  type="file"
                  accept="image/*"
                  hidden
                  onChange={(e) => {
                    if (e.target.files) setSelectedFile(e.target.files[0]);
                  }}
                />
              </Button>
            </Tooltip>

            {/* Clear Photo Button */}
            <Tooltip title="Remove Photo">
              <Button
                variant="outlined"
                color="error"
                startIcon={<DeleteIcon />}
                onClick={() => {
                  setSelectedFile(null);
                  setImagePreview(null);
                  setRemovePhoto(true);
                }}
              >
                Remove
              </Button>
            </Tooltip>
          </Stack>
        </Box>

        {/* Name */}
        <FormControl fullWidth sx={{ mb: 3 }}>
          <FormLabel>Name</FormLabel>
          <TextField
            {...register("name")}
            error={!!errors.name}
            helperText={errors.name?.message}
            variant="outlined"
          />
        </FormControl>

        {/* Company */}
        <FormControl fullWidth sx={{ mb: 3 }}>
          <FormLabel>Company</FormLabel>
          <TextField
            {...register("company")}
            error={!!errors.company}
            helperText={errors.company?.message}
            variant="outlined"
          />
        </FormControl>

        {/* Position */}
        <FormControl fullWidth sx={{ mb: 3 }}>
          <FormLabel>Position</FormLabel>
          <TextField
            {...register("position")}
            error={!!errors.position}
            helperText={errors.position?.message}
            variant="outlined"
          />
        </FormControl>

        {/* Profile Summary */}
        <FormControl fullWidth sx={{ mb: 3 }}>
          <FormLabel>About</FormLabel>
          <TextField
            {...register("profile_summary")}
            error={!!errors.profile_summary}
            helperText={errors.profile_summary?.message}
            multiline
            rows={4}
            variant="outlined"
          />
        </FormControl>

        {/* Thank-you emails */}
        <Box sx={{ mb: 3 }}>
          <FormLabel>After-meeting thank-you email</FormLabel>
          <Box>
            <FormControlLabel
              control={
                <Switch
                  checked={thankYou}
                  onChange={(e) => setThankYou(e.target.checked)}
                  slotProps={{ input: { "aria-label": "Send thank-you emails" } }}
                />
              }
              label="Email guests a thank-you after each meeting"
            />
          </Box>
          <TextField
            label="Send after (minutes)"
            type="number"
            value={thankYouDelay}
            onChange={(e) => setThankYouDelay(e.target.value)}
            disabled={!thankYou}
            error={thankYou && !!delayError}
            helperText={
              thankYou && delayError
                ? delayError
                : "How long after the meeting ends, from 5 to 60 minutes."
            }
            slotProps={{ htmlInput: { min: THANK_YOU_MIN_MINUTES, max: THANK_YOU_MAX_MINUTES } }}
            sx={{ mt: 1, maxWidth: 260 }}
          />
          <Typography variant="caption" sx={{ display: "block", mt: 0.5, color: "text.secondary" }}>
            You can switch it off for a whole schedule under Availability, or for a single booking
            from its details.
          </Typography>
        </Box>

        {/* Submit Button */}
        <Button type="submit" variant="contained" disabled={processing}>
          <ButtonContent processing={processing} defaultText="Update Profile" />
        </Button>
      </Box>
    </Card>
  );
}
