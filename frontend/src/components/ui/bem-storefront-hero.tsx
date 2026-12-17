"use client";

import { useEffect, useState } from "react";
import {
  AnimatePresence,
  LazyMotion,
  MotionConfig,
  domAnimation,
  m,
} from "motion/react";
import {
  ArrowDown,
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  Compass,
  CreditCard,
  ShieldCheck,
  ShoppingCart,
  Store,
  Ticket,
  Zap,
} from "lucide-react";

export interface HeroFeaturedProduct {
  id: number;
  name: string;
  slug: string;
  category_name: string;
  price: number;
  compare_at_price: number | null;
  stock: number;
  sold_count: number;
  image_url: string;
  is_flash_sale: boolean;
}

export interface BemHeroProps {
  storeName: string;
  products: HeroFeaturedProduct[];
  promoCode: string;
}

const CALM: [number, number, number, number] = [0.22, 1, 0.36, 1];

const rp = (n: number) => `Rp ${Math.round(n || 0).toLocaleString("id-ID")}`;

const HIGHLIGHTS = [
  "Gratis ambil pesanan di Sekretariat BEM SSMI Lt. 2",
  "Kode BEMSSMI10: diskon 10% min. belanja Rp 100.000",
  "Bayar instan via QRIS, VA, dan e-wallet DOKU",
  "Merchandise, modul kuliah, dan tiket acara resmi",
];

declare global {
  interface Window {
    addToCart?: (
      productId: number,
      variantId?: number | null,
      quantity?: number,
      openDrawer?: boolean,
    ) => Promise<boolean>;
  }
}

export default function BemStorefrontHero({
  storeName,
  products,
  promoCode,
}: BemHeroProps) {
  const [activeIdx, setActiveIdx] = useState(0);
  const [highlightIdx, setHighlightIdx] = useState(0);
  const [addingId, setAddingId] = useState<number | null>(null);

  useEffect(() => {
    const t = window.setInterval(() => {
      setHighlightIdx((i) => (i + 1) % HIGHLIGHTS.length);
    }, 4600);
    return () => window.clearInterval(t);
  }, []);

  const items = products.length > 0 ? products : [];
  const current = items[activeIdx % Math.max(1, items.length)];

  const stepProduct = (dir: number) => {
    if (!items.length) return;
    setActiveIdx((i) => (i + dir + items.length) % items.length);
  };

  const quickAdd = async (id: number) => {
    if (!window.addToCart) return;
    setAddingId(id);
    try {
      await window.addToCart(id, null, 1, true);
    } finally {
      setAddingId(null);
    }
  };

  return (
    <LazyMotion features={domAnimation}>
      <MotionConfig reducedMotion="user">
        <div className="bem-hero-root mx-auto w-full max-w-none min-w-0 px-4 pt-6 pb-8 sm:px-6 lg:px-8 xl:px-10 sm:pt-10 sm:pb-12">
          <div className="grid min-w-0 grid-cols-1 items-center gap-8 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,0.88fr)] lg:gap-12">
            {/* Left Column: Nautical Poster Hero on Sea-Chart Canvas */}
            <m.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.36, ease: CALM }}
              className="flex min-w-0 flex-col items-center text-center lg:items-start lg:text-left"
            >
              <div className="mb-5 flex flex-wrap items-center justify-center gap-3 lg:justify-start">
                <div className="h-14 w-14 overflow-hidden rounded-full border-2 border-[#23303d] bg-[#fffdf7] p-1 shadow-[3px_4px_0_#082f52] sm:h-16 sm:w-16">
                  <img
                    src="/static/images/logo-bem-ssmi.svg"
                    alt="Logo BEM SSMI"
                    className="h-full w-full object-contain"
                  />
                </div>
                <span className="inline-flex items-center gap-2 rounded-full border border-[#e3c98c]/50 bg-[#0d4a7c]/80 px-3.5 py-1.5 text-xs font-semibold text-[#f4e4bc]">
                  <Compass size={15} className="shrink-0 text-[#e3c98c]" aria-hidden="true" />
                  <span>{storeName}</span>
                </span>
              </div>

              <h1 className="m-0 uppercase">
                <span className="poster-title block text-[34px] sm:text-[48px] lg:text-[52px]">
                  Merchandise Resmi
                </span>
                <span className="poster-title-accent mt-1 block text-[30px] sm:text-[42px] lg:text-[46px]">
                  BEM SSMI Store
                </span>
              </h1>

              <p className="mt-4 max-w-[36rem] text-[15px] leading-[1.6] text-[#f4e4bc]/90 sm:text-base">
                Merchandise resmi, perlengkapan kuliah, dan tiket acara BEM SSMI dengan pembayaran DOKU.
              </p>

              {/* Signature Taped Parchment Notice */}
              <div className="parchment-surface relative mt-6 w-full max-w-[36rem] rounded-[12px] px-5 py-4 text-left">
                <span
                  aria-hidden="true"
                  className="tape-strip -top-2 left-4 -rotate-6"
                />
                <span
                  aria-hidden="true"
                  className="tape-strip -top-2 right-4 rotate-6"
                />
                <div className="flex items-center gap-2 font-['Fredoka',sans-serif] text-[14px] font-bold text-[#2b6a28]">
                  <ShieldCheck size={16} className="shrink-0" aria-hidden="true" />
                  <span>Info Toko dan Promo</span>
                </div>
                <div className="relative mt-1 min-h-[24px] overflow-hidden text-[13.5px] font-semibold text-[#23303d]">
                  <AnimatePresence mode="wait" initial={false}>
                    <m.span
                      key={highlightIdx}
                      initial={{ opacity: 0, y: 4 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -4 }}
                      transition={{ duration: 0.22, ease: CALM }}
                      className="block"
                    >
                      {HIGHLIGHTS[highlightIdx]}
                    </m.span>
                  </AnimatePresence>
                </div>
              </div>

              {/* Dual Treasure CTA Buttons */}
              <div className="mt-6 flex w-full max-w-[36rem] flex-wrap items-center justify-center gap-3 lg:justify-start">
                <a
                  href="/katalog"
                  className="btn-treasure bg-[#2e6f2c] text-[15px] text-[#f4e4bc] hover:bg-[#357732] max-sm:flex-1"
                >
                  <span>Belanja Sekarang</span>
                  <ArrowRight size={16} aria-hidden="true" />
                </a>
                <a
                  href="/katalog?flash=1"
                  className="btn-treasure bg-[#f4e4bc] text-[15px] text-[#2a5c94] hover:bg-[#e3c98c] max-sm:flex-1"
                >
                  <Zap size={16} className="text-[#b82e1f]" aria-hidden="true" />
                  <span>Lihat Flash Sale</span>
                </a>
              </div>

              {/* Quick-Jump Ocean Pill Links */}
              <div className="mt-4 flex flex-wrap items-center justify-center gap-2 lg:justify-start">
                <a
                  href="#kategori"
                  className="inline-flex items-center gap-1.5 rounded-full border border-[#e3c98c]/45 bg-[#0d4a7c]/75 px-3 py-1.5 text-xs font-semibold text-[#f4e4bc] transition-colors duration-150 hover:bg-[#1f7bb5]/80"
                >
                  <ArrowDown size={12} aria-hidden="true" />
                  <span>Kategori</span>
                </a>
                <a
                  href="#terlaris"
                  className="inline-flex items-center gap-1.5 rounded-full border border-[#e3c98c]/45 bg-[#0d4a7c]/75 px-3 py-1.5 text-xs font-semibold text-[#f4e4bc] transition-colors duration-150 hover:bg-[#1f7bb5]/80"
                >
                  <ArrowDown size={12} aria-hidden="true" />
                  <span>Produk Terlaris</span>
                </a>
                <a
                  href="#voucher"
                  className="inline-flex items-center gap-1.5 rounded-full border border-[#e3c98c]/45 bg-[#0d4a7c]/75 px-3 py-1.5 text-xs font-semibold text-[#f4e4bc] transition-colors duration-150 hover:bg-[#1f7bb5]/80"
                >
                  <ArrowDown size={12} aria-hidden="true" />
                  <span>Voucher Promo</span>
                </a>
              </div>
            </m.div>

            {/* Right Column: Stacked Parchment Product Spotlight + Quick Tiles */}
            <div className="grid min-w-0 gap-4">
              {current && (
                <m.div
                  initial={{ opacity: 0, y: 12 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.38, delay: 0.06, ease: CALM }}
                  className="relative min-w-0"
                >
                  {/* Stacked sand sheet underneath */}
                  <div
                    aria-hidden="true"
                    className="pointer-events-none absolute inset-0 -rotate-[1.3deg] rounded-[14px] border-[2.5px] border-[#23303d] bg-[#e3c98c] shadow-[4px_5px_0_#082f52]"
                  />

                  <div className="parchment-surface relative flex min-w-0 w-full flex-col justify-between rounded-[14px] p-5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-1.5 rounded-[6px] border-2 border-[#23303d] bg-[#b82e1f] px-2.5 py-0.5 font-['Barlow_Condensed',sans-serif] text-[12px] font-bold uppercase tracking-[0.04em] text-[#f4e4bc] shadow-[2px_2px_0_#082f52]">
                        <Store size={13} aria-hidden="true" />
                        Sorotan Produk
                      </span>
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => stepProduct(-1)}
                          aria-label="Produk sebelumnya"
                          className="grid h-8 w-8 place-items-center rounded-[8px] border-2 border-[#23303d] bg-[#fff9ea] text-[#23303d] transition-colors duration-150 hover:bg-[#e3c98c]"
                        >
                          <ChevronLeft size={16} aria-hidden="true" />
                        </button>
                        <button
                          type="button"
                          onClick={() => stepProduct(1)}
                          aria-label="Produk berikutnya"
                          className="grid h-8 w-8 place-items-center rounded-[8px] border-2 border-[#23303d] bg-[#fff9ea] text-[#23303d] transition-colors duration-150 hover:bg-[#e3c98c]"
                        >
                          <ChevronRight size={16} aria-hidden="true" />
                        </button>
                      </div>
                    </div>

                    <AnimatePresence mode="wait" initial={false}>
                      <m.div
                        key={current.id}
                        initial={{ opacity: 0, x: 8 }}
                        animate={{ opacity: 1, x: 0 }}
                        exit={{ opacity: 0, x: -8 }}
                        transition={{ duration: 0.2, ease: CALM }}
                        className="my-4 flex items-center gap-4 rounded-[10px] border-2 border-[#23303d]/20 bg-[#fffdf7] p-3"
                      >
                        <a
                          href={`/produk/${current.slug}`}
                          className="block h-20 w-20 shrink-0 overflow-hidden rounded-[8px] border-2 border-[#23303d] bg-[#fffdf7] sm:h-24 sm:w-24"
                        >
                          <img
                            src={current.image_url}
                            alt={current.name}
                            className="h-full w-full object-cover"
                          />
                        </a>
                        <div className="min-w-0 flex-1">
                          <div className="font-['Barlow_Condensed',sans-serif] text-[13px] font-semibold text-[#2a5c94]">
                            {current.category_name}
                          </div>
                          <a
                            href={`/produk/${current.slug}`}
                            className="mt-0.5 block truncate font-['Fredoka',sans-serif] text-[15px] font-semibold text-[#23303d] hover:text-[#2a5c94] hover:underline"
                          >
                            {current.name}
                          </a>
                          <div className="mt-1 flex items-baseline gap-2">
                            <span className="text-[16px] font-bold text-[#23303d] tabular-nums">
                              {rp(current.price)}
                            </span>
                            {current.compare_at_price && current.compare_at_price > current.price && (
                              <span className="text-xs text-[#556270] line-through tabular-nums">
                                {rp(current.compare_at_price)}
                              </span>
                            )}
                          </div>
                          <div className="mt-1 text-xs font-medium text-[#556270] tabular-nums">
                            Terjual {current.sold_count} • Stok {current.stock}
                          </div>
                        </div>
                      </m.div>
                    </AnimatePresence>

                    <div className="flex items-center gap-2.5">
                      <button
                        type="button"
                        disabled={addingId === current.id || current.stock <= 0}
                        onClick={() => quickAdd(current.id)}
                        className="btn-treasure min-h-[40px] flex-1 bg-[#2e6f2c] px-4 py-2 text-[13.5px] text-[#f4e4bc] hover:bg-[#357732] disabled:opacity-50"
                      >
                        <ShoppingCart size={15} aria-hidden="true" />
                        <span>{addingId === current.id ? "Menambahkan..." : "Tambah ke Keranjang"}</span>
                      </button>
                      <a
                        href={`/produk/${current.slug}`}
                        className="btn-treasure min-h-[40px] bg-[#fff9ea] px-4 py-2 text-[13.5px] text-[#23303d] hover:bg-[#e3c98c]"
                      >
                        Detail
                      </a>
                    </div>
                  </div>
                </m.div>
              )}

              <div className="grid grid-cols-2 gap-3.5">
                <a
                  href="#voucher"
                  className="parchment-surface flex flex-col justify-between rounded-[12px] p-4 transition-transform duration-150 ease-[cubic-bezier(0.22,1,0.36,1)] hover:-translate-y-0.5"
                >
                  <span className="inline-flex w-fit items-center gap-1.5 rounded-[4px] border border-[#23303d]/35 bg-[#e3c98c] px-2 py-0.5 font-['Barlow_Condensed',sans-serif] text-[12px] font-bold text-[#23303d]">
                    <Ticket size={12} aria-hidden="true" />
                    Kode promo
                  </span>
                  <div className="mt-2.5">
                    <div className="font-['Fredoka',sans-serif] text-[14.5px] font-semibold text-[#23303d]">
                      Kode {promoCode}
                    </div>
                    <div className="text-xs text-[#556270]">Diskon 10% mahasiswa</div>
                  </div>
                </a>

                <a
                  href="/lacak-pesanan"
                  className="parchment-surface flex flex-col justify-between rounded-[12px] p-4 transition-transform duration-150 ease-[cubic-bezier(0.22,1,0.36,1)] hover:-translate-y-0.5"
                >
                  <span className="inline-flex w-fit items-center gap-1.5 rounded-[4px] border border-[#2b6a28]/35 bg-[#e5f2d6] px-2 py-0.5 font-['Barlow_Condensed',sans-serif] text-[12px] font-bold text-[#2b6a28]">
                    <CreditCard size={12} aria-hidden="true" />
                    Pembayaran DOKU
                  </span>
                  <div className="mt-2.5">
                    <div className="font-['Fredoka',sans-serif] text-[14.5px] font-semibold text-[#23303d]">
                      Lacak Pesanan
                    </div>
                    <div className="text-xs text-[#556270]">QRIS &amp; Multi VA</div>
                  </div>
                </a>
              </div>
            </div>
          </div>
        </div>
      </MotionConfig>
    </LazyMotion>
  );
}
