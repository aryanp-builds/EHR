"use client";

import { useState } from "react";
import { useTheme } from "next-themes";
import {
  Palette, Bell, ShieldAlert, Languages, Lock, Monitor, Moon, Sun, LogOut,
} from "lucide-react";
import { Card } from "@/components/ui/card";
import { Switch } from "@/components/ui/switch";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { cn } from "@/lib/utils";
import { useAuth } from "@/features/auth/use-auth";

const THEMES = [
  { value: "light", label: "Light", icon: Sun },
  { value: "dark", label: "Dark", icon: Moon },
  { value: "system", label: "System", icon: Monitor },
];

function Section({ icon: Icon, title, description, children }: {
  icon: typeof Bell; title: string; description?: string; children: React.ReactNode;
}) {
  return (
    <Card className="p-6">
      <div className="mb-4 flex items-start gap-3">
        <span className="grid h-10 w-10 place-items-center rounded-xl bg-primary/10 text-primary"><Icon className="h-5 w-5" /></span>
        <div>
          <h3 className="text-sm font-semibold">{title}</h3>
          {description && <p className="text-sm text-muted-foreground">{description}</p>}
        </div>
      </div>
      {children}
    </Card>
  );
}

function Toggle({ label, description, defaultChecked = false }: { label: string; description?: string; defaultChecked?: boolean }) {
  const [on, setOn] = useState(defaultChecked);
  return (
    <div className="flex items-center justify-between py-2.5">
      <div className="pr-4">
        <p className="text-sm font-medium">{label}</p>
        {description && <p className="text-xs text-muted-foreground">{description}</p>}
      </div>
      <Switch checked={on} onCheckedChange={setOn} />
    </div>
  );
}

export function SettingsView() {
  const { theme, setTheme } = useTheme();
  const { logout } = useAuth();

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Section icon={Palette} title="Appearance" description="Customize how the platform looks.">
        <div className="grid grid-cols-3 gap-2">
          {THEMES.map((t) => {
            const active = theme === t.value;
            return (
              <button
                key={t.value}
                onClick={() => setTheme(t.value)}
                className={cn(
                  "flex flex-col items-center gap-2 rounded-xl border p-4 text-sm font-medium transition-all",
                  active ? "border-primary bg-primary/5 text-primary shadow-glow" : "hover:border-primary/40",
                )}
              >
                <t.icon className="h-5 w-5" />
                {t.label}
              </button>
            );
          })}
        </div>
      </Section>

      <Section icon={Languages} title="Language & region" description="Set your preferred language.">
        <select className="h-11 w-full rounded-lg border border-input bg-background px-3.5 text-sm">
          <option>English (US)</option>
          <option>English (UK)</option>
          <option>हिन्दी</option>
          <option>Español</option>
          <option>Français</option>
        </select>
      </Section>

      <Section icon={Bell} title="Notifications" description="Choose what you're notified about.">
        <div className="divide-y">
          <Toggle label="Access requests" description="When a provider requests your records" defaultChecked />
          <Toggle label="Upload confirmations" description="When a record is anchored on-chain" defaultChecked />
          <Toggle label="Security alerts" description="Unusual access or policy changes" defaultChecked />
        </div>
      </Section>

      <Section icon={ShieldAlert} title="Security" description="Protect your identity and keys.">
        <div className="divide-y">
          <Toggle label="Two-factor authentication" description="Require a second factor at sign-in" />
          <Toggle label="Require re-auth for grants" description="Confirm identity before granting access" defaultChecked />
        </div>
        <Separator className="my-3" />
        <Button variant="outline" className="w-full" onClick={() => logout()}>
          <LogOut className="h-4 w-4" /> Sign out of all sessions
        </Button>
      </Section>

      <Section icon={Lock} title="Privacy" description="Control how your data is used.">
        <div className="divide-y">
          <Toggle label="Anonymous usage analytics" description="Help improve the platform" />
          <Toggle label="Discoverable profile" description="Let verified providers find you" defaultChecked />
        </div>
      </Section>
    </div>
  );
}
