import { z } from 'zod';

export const feedbackFormSchema = z
  .object({
    actual_cycle_length: z.coerce
      .number()
      .min(14.0, 'Actual cycle length must be at least 14.0 days')
      .max(70.0, 'Actual cycle length cannot exceed 70.0 days'),
    actual_ovulation_day: z
      .union([
        z.literal(''),
        z.coerce
          .number()
          .min(5.0, 'Observed ovulation day must be at least 5.0 days'),
      ])
      .optional()
      .nullable(),
    notes: z
      .string()
      .max(500, 'Notes cannot exceed 500 characters')
      .optional()
      .nullable(),
  })
  .refine(
    (data) => {
      if (
        data.actual_ovulation_day !== undefined &&
        data.actual_ovulation_day !== null &&
        data.actual_ovulation_day !== ''
      ) {
        const ov = Number(data.actual_ovulation_day);
        const cl = Number(data.actual_cycle_length);
        if (ov >= cl) {
          return false;
        }
        if (cl - ov < 1.0) {
          return false;
        }
      }
      return true;
    },
    {
      message: 'Observed ovulation day must precede cycle end by at least 1.0 day',
      path: ['actual_ovulation_day'],
    }
  );

export type FeedbackFormData = z.infer<typeof feedbackFormSchema>;
