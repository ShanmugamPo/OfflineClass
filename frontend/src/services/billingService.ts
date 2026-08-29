import api from './api';
import type { Subscription, SubscriptionStatus } from '../types';

interface RawSubscription {
  plan: string;
  status: SubscriptionStatus;
  credits_remaining: number;
  renews_at: string | null;
}

interface CheckoutResponse {
  checkout_url: string;
}

function mapSubscription(raw: RawSubscription): Omit<Subscription, 'id' | 'userId'> {
  return {
    plan: raw.plan,
    status: raw.status,
    creditsRemaining: raw.credits_remaining,
    renewsAt: raw.renews_at,
  };
}

/**
 * Kicks off a Dodo Payments checkout session for the given credit pack and
 * redirects the browser to the hosted checkout page. Does not resolve
 * normally on success since the browser navigates away.
 */
async function startCheckout(pack: string): Promise<void> {
  const { data } = await api.post<CheckoutResponse>('/billing/checkout', {
    pack,
  });
  window.location.href = data.checkout_url;
}

async function getSubscription(): Promise<Omit<Subscription, 'id' | 'userId'>> {
  const { data } = await api.get<RawSubscription>('/billing/subscription');
  return mapSubscription(data);
}

export const billingService = {
  startCheckout,
  getSubscription,
};

export default billingService;
