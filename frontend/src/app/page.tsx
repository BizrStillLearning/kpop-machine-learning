import Link from "next/link";

import {
  HeroArtwork,
  LatestReleases,
  NewestGroups,
  TopAlbumsTeaser,
} from "@/components/home/home-sections";
import { SystemStatus } from "@/components/system-status";
import { ButtonLink, Card, SectionHeader } from "@/components/ui";

const DISCOVER = [
  { href: "/groups?generation=gen3", title: "Gen 3", body: "Debut 2012–2017" },
  { href: "/groups?generation=gen4", title: "Gen 4", body: "Debut 2018–2022" },
  { href: "/groups?generation=gen5", title: "Gen 5", body: "Debut 2023–sekarang" },
  { href: "/groups?category=girl_group", title: "Girl group", body: "Semua generasi" },
  { href: "/groups?category=boy_group", title: "Boy group", body: "Semua generasi" },
  { href: "/albums", title: "Semua album", body: "Cari & saring katalog" },
] as const;

const TOOLS = [
  {
    href: "/compare",
    title: "Bandingkan Album",
    body: "Pilih 2–4 album dari grup mana pun dan lihat metadata serta metrik platform berdampingan.",
  },
  {
    href: "/predictions",
    title: "Prediksi Penjualan",
    body: "Estimasi penjualan 7 & 30 hari pertama — aktif hanya bila model lolos evaluasi. Saat ini belum tersedia.",
  },
] as const;

export default function HomePage() {
  return (
    <div className="space-y-14">
      <section className="relative -mt-8 overflow-hidden rounded-b-3xl bg-ink px-5 pb-12 pt-10 text-white sm:rounded-3xl sm:px-10 lg:mt-0">
        <div
          aria-hidden
          className="absolute inset-0 bg-[radial-gradient(circle_at_10%_10%,rgb(108_59_206/0.6),transparent_50%),radial-gradient(circle_at_95%_90%,rgb(255_46_136/0.35),transparent_45%)]"
        />
        <div className="relative grid items-center gap-10 lg:grid-cols-[1.1fr_1fr]">
          <div className="space-y-5">
            <p className="text-sm font-semibold uppercase tracking-widest text-accent-100">
              Portal data fandom K-pop
            </p>
            <h1 className="font-display text-4xl leading-tight tracking-wide sm:text-5xl lg:text-6xl">
              Temukan grup, album, dan chart{" "}
              <span className="bg-gradient-to-r from-brand-300 to-accent-400 bg-clip-text text-transparent">
                K-pop favoritmu
              </span>
            </h1>
            <p className="max-w-xl text-base leading-relaxed text-slate-300 sm:text-lg">
              Ratusan grup generasi 3–5 dan ribuan album beserta artwork-nya. Setiap angka
              ditampilkan bersama sumber dan statusnya. Data yang belum tersedia ditandai, bukan
              diisi 0.
            </p>
            <div className="flex flex-wrap gap-3">
              <ButtonLink href="/groups">Jelajahi grup</ButtonLink>
              <ButtonLink href="/albums" variant="ghost">
                Katalog album
              </ButtonLink>
            </div>
          </div>
          <HeroArtwork />
        </div>
      </section>

      <LatestReleases />

      <div className="grid gap-6 lg:grid-cols-[1.3fr_1fr]">
        <TopAlbumsTeaser />
        <section>
          <SectionHeader title="Jelajahi" />
          <ul className="grid grid-cols-2 gap-3">
            {DISCOVER.map((d) => (
              <li key={d.href}>
                <Link
                  href={d.href}
                  className="block h-full rounded-2xl border border-slate-200/80 bg-white p-4 shadow-card transition hover:-translate-y-0.5 hover:border-brand-300 hover:shadow-lift"
                >
                  <span className="font-display text-xl tracking-wide text-brand-700">
                    {d.title}
                  </span>
                  <span className="mt-0.5 block text-sm text-slate-600">{d.body}</span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      </div>

      <NewestGroups />

      <section className="grid gap-6 md:grid-cols-2 xl:grid-cols-[1fr_1fr_22rem]">
        {TOOLS.map((t) => (
          <Link key={t.href} href={t.href} className="group block rounded-2xl">
            <Card className="h-full p-6 transition group-hover:-translate-y-0.5 group-hover:shadow-lift">
              <h2 className="font-display text-2xl tracking-wide text-ink group-hover:text-brand-700">
                {t.title} <span aria-hidden>→</span>
              </h2>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">{t.body}</p>
            </Card>
          </Link>
        ))}
        <SystemStatus />
      </section>
    </div>
  );
}
