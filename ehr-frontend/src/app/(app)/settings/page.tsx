import { PageHeader } from "@/components/shared";
import { SettingsView } from "@/features/settings/components/settings-view";

export default function SettingsPage() {
  return (
    <>
      <PageHeader title="Settings" description="Theme, notifications, security, language, and privacy." />
      <SettingsView />
    </>
  );
}
