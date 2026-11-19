import { z } from 'zod';

export const cycleFormSchema = z
  .object({
    cycle_number: z.coerce
      .number()
      .int('Cycle number must be a whole integer')
      .min(1, 'Cycle number must be at least 1'),
    cycle_length: z.coerce
      .number()
      .min(14.0, 'Cycle length must be at least 14.0 days')
      .max(70.0, 'Cycle length cannot exceed 70.0 days'),
    ovulation_day: z
      .union([
        z.literal(''),
        z.coerce
          .number()
          .min(5.0, 'Estimated ovulation day must be at least 5.0 days'),
      ])
      .optional()
      .nullable(),
    menses_length: z
      .union([
        z.literal(''),
        z.coerce
          .number()
          .min(1.0, 'Menses length must be at least 1.0 day')
          .max(15.0, 'Menses length cannot exceed 15.0 days'),
      ])
      .optional()
      .nullable(),
    start_date: z
      .string()
      .optional()
      .refine(
        (val) => !val || /^\d{4}-\d{2}-\d{2}$/.test(val),
        'Start date must be in YYYY-MM-DD format'
      ),
  })
  .refine(
    (data) => {
      if (
        data.ovulation_day !== undefined &&
        data.ovulation_day !== null &&
        data.ovulation_day !== ''
      ) {
        const ov = Number(data.ovulation_day);
        const cl = Number(data.cycle_length);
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
      message:
        'Estimated ovulation day must be at least 1.0 day before the total cycle length',
      path: ['ovulation_day'],
    }
  );

export type CycleFormData = z.infer<typeof cycleFormSchema>;
