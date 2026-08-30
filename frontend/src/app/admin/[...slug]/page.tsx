import Dashboard from "@/components/Dashboard";

export function generateStaticParams() {
  return [
    { slug: ["overview"] },
    { slug: ["how-it-works"] },
    { slug: ["orchestration"] },
    { slug: ["alerts"] },
    { slug: ["campaigns"] },
    { slug: ["data"] },
    { slug: ["audit"] },
    { slug: ["settings"] },
    { slug: ["dashboard"] },
    { slug: ["simulator"] },
    { slug: ["logs"] },
  ];
}

export default function AdminSlugPage() {
  return <Dashboard />;
}
