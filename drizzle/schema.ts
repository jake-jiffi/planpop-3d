import { pgTable, uuid, text, integer, numeric, boolean, timestamp } from 'drizzle-orm/pg-core';

export const projects = pgTable('projects', {
  id: uuid('id').primaryKey().defaultRandom(),
  userId: uuid('user_id').notNull(),
  name: text('name').notNull(),
  status: text('status').notNull().default('pending'),

  // Input settings
  inputFilePath: text('input_file_path'),
  inputFileType: text('input_file_type'),
  scaleValue: numeric('scale_value'),
  scaleUnit: text('scale_unit').default('mm'),
  scaleConfidence: text('scale_confidence'),
  wallHeightMm: integer('wall_height_mm').default(2400),
  wallThicknessMm: integer('wall_thickness_mm').default(110),
  includeCeiling: boolean('include_ceiling').default(true),

  // Output
  detectedAreaSqm: numeric('detected_area_sqm'),
  modelGlbPath: text('model_glb_path'),
  modelObjPath: text('model_obj_path'),
  modelMtlPath: text('model_mtl_path'),
  readmePath: text('readme_path'),

  // Metadata
  errorMessage: text('error_message'),
  processingStartedAt: timestamp('processing_started_at', { withTimezone: true }),
  processingCompletedAt: timestamp('processing_completed_at', { withTimezone: true }),
  createdAt: timestamp('created_at', { withTimezone: true }).defaultNow(),
  updatedAt: timestamp('updated_at', { withTimezone: true }).defaultNow(),
});

export const orders = pgTable('orders', {
  id: uuid('id').primaryKey().defaultRandom(),
  userId: uuid('user_id').notNull(),
  projectId: uuid('project_id').references(() => projects.id),
  stripeCheckoutId: text('stripe_checkout_id'),
  stripePaymentIntentId: text('stripe_payment_intent_id'),
  amountCents: integer('amount_cents'),
  currency: text('currency').default('aud'),
  status: text('status').notNull().default('pending'),
  idempotencyKey: text('idempotency_key').unique(),
  createdAt: timestamp('created_at', { withTimezone: true }).defaultNow(),
});

export const userCredits = pgTable('user_credits', {
  userId: uuid('user_id').primaryKey(),
  balance: integer('balance').default(0),
  updatedAt: timestamp('updated_at', { withTimezone: true }).defaultNow(),
});

export const creditTransactions = pgTable('credit_transactions', {
  id: uuid('id').primaryKey().defaultRandom(),
  userId: uuid('user_id').notNull(),
  amount: integer('amount').notNull(),
  reason: text('reason'),
  orderId: uuid('order_id').references(() => orders.id),
  projectId: uuid('project_id').references(() => projects.id),
  createdAt: timestamp('created_at', { withTimezone: true }).defaultNow(),
});
