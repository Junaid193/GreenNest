import { ArrowRight, HeartHandshake, Leaf, ShieldCheck, Sprout, Truck } from 'lucide-react';
import Breadcrumbs from '../components/common/Breadcrumbs';
import Button from '../components/common/Button';
import heroPlantsImg from '../assets/hero-plants.jpg';

export default function AboutPage() {
  return (
    <div className="bg-[#FAF8F3]">
      <section className="border-b border-[#252B23]/8 bg-[#F5F0E5] py-12 sm:py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <Breadcrumbs items={[{ label: 'Home', to: '/' }, { label: 'About' }]} />

          <div className="mt-6 grid items-center gap-10 lg:grid-cols-12">
            <div className="lg:col-span-6">
              <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#77736A]">
                Our Story
              </p>
              <h1 className="mt-3 font-display text-3xl font-semibold leading-tight text-[#252B23] sm:text-5xl">
                Rooted in mindful living and healthy <span className="italic text-[#1B472A]">botanicals</span>
              </h1>
              <p className="mt-4 text-base leading-relaxed text-[#77736A]">
                GreenNest connects plant lovers directly with vetted local nurseries. Every plant is inspected for root health, packed in breathable eco-conscious boxes, and delivered with clear care instructions tailored to your home&apos;s light and lifestyle.
              </p>
              <div className="mt-7 flex flex-wrap gap-3">
                <Button to="/products" variant="primary" size="md">
                  Browse Plants
                  <ArrowRight className="h-4 w-4" />
                </Button>
                <Button to="/seller/register" variant="secondary" size="md">
                  Partner With Us
                </Button>
              </div>
            </div>

            <div className="lg:col-span-6">
              <div className="overflow-hidden rounded-3xl border border-[#252B23]/10 bg-white shadow-[0_12px_32px_rgba(18,61,37,0.08)]">
                <img
                  src={heroPlantsImg}
                  alt="GreenNest curated nursery plants"
                  className="aspect-[16/10] w-full object-cover"
                />
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
          {[
            {
              icon: Sprout,
              title: 'Nursery-Grown Quality',
              body: 'Each plant is nurtured by approved growers before passing quality checks.',
            },
            {
              icon: Truck,
              title: 'Safe Transit Packaging',
              body: 'Cushioned, ventilated boxes keep foliage and pots upright in transit.',
            },
            {
              icon: ShieldCheck,
              title: 'Transparent Care Specs',
              body: 'Clear sunlight, watering, humidity, and pet-safety metadata on every listing.',
            },
            {
              icon: HeartHandshake,
              title: 'Verified Marketplace',
              body: 'Support independent nurseries across India with protected Razorpay & COD checkout.',
            },
          ].map(({ icon: Icon, title, body }) => (
            <div
              key={title}
              className="rounded-2xl border border-[#252B23]/8 bg-white p-6 shadow-[0_2px_12px_rgba(18,61,37,0.04)]"
            >
              <span className="inline-flex h-10 w-10 items-center justify-center rounded-full bg-[#F5F0E5] text-[#123D25]">
                <Icon className="h-5 w-5" />
              </span>
              <h2 className="mt-4 font-display text-lg font-semibold text-[#252B23]">{title}</h2>
              <p className="mt-2 text-sm leading-relaxed text-[#77736A]">{body}</p>
            </div>
          ))}
        </div>

        <div className="mt-10 rounded-3xl border border-[#252B23]/8 bg-white p-8 text-center">
          <Leaf className="mx-auto h-7 w-7 text-[#123D25]" />
          <h2 className="mt-3 font-display text-2xl font-semibold text-[#252B23]">
            Ready to bring nature indoors?
          </h2>
          <p className="mx-auto mt-2 max-w-lg text-sm text-[#77736A]">
            Explore our living collection of air-purifying foliage, flowering pots, succulents, and herbs.
          </p>
          <div className="mt-5">
            <Button to="/categories" variant="primary" size="md">
              Explore Categories
            </Button>
          </div>
        </div>
      </section>
    </div>
  );
}
