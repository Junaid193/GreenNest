import { Clock, HelpCircle, Mail, MapPin, Package, ShieldCheck } from 'lucide-react';
import { Link } from 'react-router-dom';
import Breadcrumbs from '../components/common/Breadcrumbs';
import Button from '../components/common/Button';

export default function ContactPage() {
  return (
    <div className="bg-[#FAF8F3]">
      <section className="border-b border-[#252B23]/8 bg-[#F5F0E5] py-12">
        <div className="mx-auto max-w-5xl px-4 sm:px-6 lg:px-8">
          <Breadcrumbs items={[{ label: 'Home', to: '/' }, { label: 'Contact' }]} />
          <p className="mt-5 text-xs font-semibold uppercase tracking-[0.2em] text-[#77736A]">
            Customer Support
          </p>
          <h1 className="mt-2 font-display text-3xl font-semibold text-[#252B23] sm:text-4xl">
            We&apos;re here to help your plants thrive
          </h1>
          <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[#77736A]">
            Have a question about an order, plant care, delivery availability, or partnering as a nursery seller? Reach out or manage your orders directly from your account.
          </p>
        </div>
      </section>

      <section className="mx-auto max-w-5xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="grid gap-6 md:grid-cols-3">
          <div className="rounded-2xl border border-[#252B23]/8 bg-white p-6 shadow-[0_2px_12px_rgba(18,61,37,0.04)]">
            <span className="inline-flex h-10 w-10 items-center justify-center rounded-full bg-[#F5F0E5] text-[#123D25]">
              <Mail className="h-5 w-5" />
            </span>
            <h2 className="mt-4 font-display text-lg font-semibold text-[#252B23]">Email Support</h2>
            <p className="mt-1.5 text-sm text-[#77736A]">
              For order queries, account help, or nursery inquiries:
            </p>
            <a
              href="mailto:support@greennest.in"
              className="mt-3 inline-block text-sm font-semibold text-[#123D25] hover:underline"
            >
              support@greennest.in
            </a>
          </div>

          <div className="rounded-2xl border border-[#252B23]/8 bg-white p-6 shadow-[0_2px_12px_rgba(18,61,37,0.04)]">
            <span className="inline-flex h-10 w-10 items-center justify-center rounded-full bg-[#F5F0E5] text-[#123D25]">
              <Clock className="h-5 w-5" />
            </span>
            <h2 className="mt-4 font-display text-lg font-semibold text-[#252B23]">Support Hours</h2>
            <p className="mt-1.5 text-sm text-[#77736A]">Monday – Saturday</p>
            <p className="mt-1 text-sm font-medium text-[#252B23]">9:00 AM – 6:00 PM IST</p>
          </div>

          <div className="rounded-2xl border border-[#252B23]/8 bg-white p-6 shadow-[0_2px_12px_rgba(18,61,37,0.04)]">
            <span className="inline-flex h-10 w-10 items-center justify-center rounded-full bg-[#F5F0E5] text-[#123D25]">
              <MapPin className="h-5 w-5" />
            </span>
            <h2 className="mt-4 font-display text-lg font-semibold text-[#252B23]">Nursery Hub</h2>
            <p className="mt-1.5 text-sm text-[#77736A]">
              Bengaluru, Karnataka, India — partnering with verified growers nationwide.
            </p>
          </div>
        </div>

        <div className="mt-8 grid gap-6 rounded-3xl border border-[#252B23]/8 bg-white p-7 sm:grid-cols-2">
          <div>
            <h2 className="flex items-center gap-2 font-display text-xl font-semibold text-[#252B23]">
              <HelpCircle className="h-5 w-5 text-[#123D25]" />
              Quick Self-Service
            </h2>
            <p className="mt-2 text-sm text-[#77736A]">
              Track live shipments, cancel eligible orders, or update your delivery addresses anytime from your customer dashboard.
            </p>
            <div className="mt-5 flex flex-wrap gap-3">
              <Button to="/orders" variant="primary" size="sm">
                <Package className="h-4 w-4" />
                Track Orders
              </Button>
              <Button to="/addresses" variant="secondary" size="sm">
                Manage Addresses
              </Button>
            </div>
          </div>

          <div className="rounded-2xl bg-[#F5F0E5] p-5">
            <h3 className="flex items-center gap-2 text-sm font-semibold text-[#252B23]">
              <ShieldCheck className="h-4 w-4 text-[#123D25]" />
              Want to sell your plants on GreenNest?
            </h3>
            <p className="mt-2 text-xs leading-relaxed text-[#77736A]">
              Apply through our seller onboarding flow to get your nursery verified by our team.
            </p>
            <Link
              to="/seller/register"
              className="mt-3 inline-block text-xs font-semibold text-[#123D25] underline hover:text-[#1B472A]"
            >
              Open Seller Application →
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
