import { PageHeader } from "@/components/shared";
import { ProfileView } from "@/features/profile/components/profile-view";

export default function ProfilePage() {
  return (
    <>
      <PageHeader title="Profile" description="Your identity, attributes, and on-chain permissions." />
      <ProfileView />
    </>
  );
}
