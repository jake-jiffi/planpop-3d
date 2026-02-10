import { NextRequest, NextResponse } from 'next/server';

/**
 * POST /api/webhook/stripe
 *
 * Stripe webhook endpoint. In production this will verify the webhook
 * signature, process payment events, and update user credits.
 *
 * Currently a stub that logs the event and returns 200 OK.
 */
export async function POST(req: NextRequest): Promise<NextResponse> {
  // TODO: Verify Stripe webhook signature using stripe.webhooks.constructEvent()
  // const signature = req.headers.get('stripe-signature');
  // if (!signature) {
  //   return NextResponse.json({ error: 'Missing stripe-signature header' }, { status: 400 });
  // }
  //
  // const body = await req.text();
  // const event = stripe.webhooks.constructEvent(body, signature, process.env.STRIPE_WEBHOOK_SECRET!);

  try {
    const body: unknown = await req.json();
    const event = body as { type?: string; id?: string; data?: unknown };

    console.log('[Stripe Webhook] Event received', {
      type: event.type ?? 'unknown',
      id: event.id ?? 'unknown',
    });

    // TODO: Handle specific event types:
    // - payment_intent.succeeded → add credits to user
    // - checkout.session.completed → activate subscription
    // - payment_intent.payment_failed → notify user
    // - customer.subscription.deleted → revoke access
    //
    // Use idempotency key (event.id) to prevent double processing.

    return NextResponse.json(
      { received: true },
      { status: 200 }
    );
  } catch (error) {
    console.error('[Stripe Webhook] Processing failed', {
      error: error instanceof Error ? error.message : error,
    });

    return NextResponse.json(
      { error: 'Webhook processing failed' },
      { status: 500 }
    );
  }
}
