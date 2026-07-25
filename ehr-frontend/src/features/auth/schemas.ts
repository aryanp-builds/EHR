import { z } from "zod";

export const loginSchema = z.object({
  email: z.string().email("Enter a valid email"),
  password: z.string().min(1, "Password is required"),
});
export type LoginValues = z.infer<typeof loginSchema>;

export const roleSchema = z.enum(["patient", "doctor", "admin", "nurse", "lab"]);

export const personalSchema = z
  .object({
    name: z.string().min(2, "Enter your full name"),
    email: z.string().email("Enter a valid email"),
    phone: z.string().optional(),
    password: z.string().min(8, "At least 8 characters"),
    confirmPassword: z.string(),
  })
  .refine((v) => v.password === v.confirmPassword, {
    message: "Passwords do not match",
    path: ["confirmPassword"],
  });
export type PersonalValues = z.infer<typeof personalSchema>;

export const professionalSchema = z.object({
  registrationNumber: z.string().min(2, "Required"),
  specialization: z.string().min(2, "Required"),
  department: z.string().optional(),
  hospital: z.string().min(2, "Required"),
  yearsOfExperience: z.coerce.number().min(0).max(70).optional(),
  licenseExpiry: z.string().optional(),
});
export type ProfessionalValues = z.infer<typeof professionalSchema>;
