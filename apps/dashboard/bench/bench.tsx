/** Une mise en situation par primitive, proche des écrans prévus. Textes d'essai, aucune donnée. */
import { useState } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { buttonClassName } from "@/components/ui/button-style";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogTrigger,
} from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import {
  Menu,
  MenuContent,
  MenuItem,
  MenuLink,
  MenuSeparator,
  MenuTrigger,
} from "@/components/ui/menu";
import { Select } from "@/components/ui/select";
import { Skeleton, SkeletonGroup } from "@/components/ui/skeleton";
import { StatusBadge } from "@/components/ui/status-badge";
import { Switch } from "@/components/ui/switch";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Tab, TabPanel, Tabs, TabsList } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { Tooltip } from "@/components/ui/tooltip";

const LEVELS = [
  { value: "executive", label: "Direction" },
  { value: "lead", label: "Responsable" },
  { value: "specialist", label: "Spécialiste" },
  { value: "none", label: "Niveau indisponible", disabled: true },
];

function DotsIcon() {
  return (
    <svg aria-hidden="true" viewBox="0 0 16 16" fill="currentColor">
      <circle cx="3" cy="8" r="1.25" />
      <circle cx="8" cy="8" r="1.25" />
      <circle cx="13" cy="8" r="1.25" />
    </svg>
  );
}

function AgentList() {
  const [confirming, setConfirming] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string>();
  const [last, setLast] = useState("aucune");
  return (
    <section>
      <h2 className="text-lg font-semibold">Liste</h2>
      <Table caption="Agents d'essai">
        <TableHeader>
          <TableRow>
            <TableHead>Nom</TableHead>
            <TableHead>Statut</TableHead>
            <TableHead>Département</TableHead>
            <TableHead>
              <span className="sr-only">Actions</span>
            </TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          <TableRow>
            <TableHead scope="row">Agent d&apos;essai</TableHead>
            <TableCell>
              <StatusBadge tone="info">Au travail</StatusBadge>
            </TableCell>
            <TableCell>Département d&apos;essai</TableCell>
            <TableCell className="text-right">
              <Menu>
                <Tooltip label="Actions sur l'agent d'essai">
                  <MenuTrigger render={<Button variant="ghost" size="icon" />}>
                    <DotsIcon />
                  </MenuTrigger>
                </Tooltip>
                <MenuContent>
                  <MenuLink href="#profil">Voir le profil</MenuLink>
                  <MenuItem onClick={() => setLast("modifier")}>
                    Modifier
                  </MenuItem>
                  <MenuItem disabled>Réactiver</MenuItem>
                  <MenuSeparator />
                  <MenuItem destructive onClick={() => setConfirming(true)}>
                    Supprimer…
                  </MenuItem>
                </MenuContent>
              </Menu>
            </TableCell>
          </TableRow>
        </TableBody>
      </Table>
      <p>Dernière action : {last}</p>
      <ConfirmDialog
        open={confirming}
        onOpenChange={(open) => {
          setConfirming(open);
          setError(undefined);
        }}
        title="Supprimer l'agent d'essai ?"
        description="Il ne recevra plus de tâches. Son historique est conservé."
        confirmLabel="Supprimer l'agent"
        destructive
        loading={loading}
        error={error}
        onConfirm={() => {
          setLoading(true);
          setError(undefined);
          setTimeout(() => {
            setLoading(false);
            setError("La suppression a échoué. Réessayez.");
          }, 400);
        }}
      />
      <div className="row">
        {(
          ["neutral", "success", "warning", "info", "destructive"] as const
        ).map((tone) => (
          <StatusBadge key={tone} tone={tone}>
            {`Statut ${tone}`}
          </StatusBadge>
        ))}
      </div>
    </section>
  );
}

function AgentForm() {
  return (
    <section>
      <Card aria-labelledby="form-title">
        <CardHeader>
          <CardTitle id="form-title" level={2}>
            Formulaire
          </CardTitle>
          <CardDescription>Champs, choix et réglages</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-5">
          <Field label="Nom" required>
            {(control) => <Input {...control} name="nom" />}
          </Field>
          <Field
            label="Rôle"
            description="Une phrase courte."
            error="Le rôle est obligatoire."
          >
            {(control) => <Input {...control} name="role" />}
          </Field>
          <Field label="Niveau">
            {(control) => <Select {...control} name="niveau" items={LEVELS} />}
          </Field>
          <Field label="Instructions">
            {(control) => (
              <Textarea
                {...control}
                name="instructions"
                placeholder="Consignes données à l'agent"
              />
            )}
          </Field>
          <Checkbox
            name="supprimes"
            label="Afficher les agents supprimés"
            description="Ils restent dans l'historique."
          />
          <Checkbox label="Case cochée" defaultChecked />
          <Checkbox label="Case indisponible" disabled />
          <Switch
            label="Agent actif"
            description="Un agent inactif ne reçoit plus de tâches."
          />
          <Switch label="Réglage activé" defaultChecked />
        </CardContent>
      </Card>
    </section>
  );
}

function AgentProfile() {
  return (
    <section id="profil">
      <h2 className="text-lg font-semibold">Profil</h2>
      <Tabs defaultValue="profil">
        <TabsList label="Sections du profil">
          <Tab value="profil">Profil</Tab>
          <Tab value="instructions">Instructions</Tab>
          <Tab value="permissions">Permissions</Tab>
          <Tab value="historique">Historique</Tab>
        </TabsList>
        <TabPanel value="profil">Contenu du profil</TabPanel>
        <TabPanel value="instructions">Contenu des instructions</TabPanel>
        <TabPanel value="permissions">Contenu des permissions</TabPanel>
        <TabPanel value="historique">Contenu de l&apos;historique</TabPanel>
      </Tabs>
      <div className="row">
        <Dialog>
          <DialogTrigger render={<Button variant="outline" />}>
            Créer une tâche
          </DialogTrigger>
          <DialogContent
            title="Créer une tâche"
            description="La tâche sera ajoutée à la liste."
            footer={
              <>
                <DialogClose render={<Button variant="outline" />}>
                  Annuler
                </DialogClose>
                <Button>Créer</Button>
              </>
            }
          >
            <div className="flex flex-col gap-5">
              <Field label="Titre" required>
                {(control) => <Input {...control} name="titre" />}
              </Field>
              <Field label="Priorité">
                {(control) => <Select {...control} items={LEVELS} />}
              </Field>
              <Field label="Description">
                {(control) => <Textarea {...control} name="description" />}
              </Field>
            </div>
          </DialogContent>
        </Dialog>
      </div>
    </section>
  );
}

function States() {
  const [clicks, setClicks] = useState(0);
  return (
    <section>
      <h2 className="text-lg font-semibold">Boutons et états</h2>
      <div className="row">
        <Button onClick={() => setClicks(clicks + 1)}>Principal</Button>
        <Button variant="secondary">Secondaire</Button>
        <Button variant="outline">Contour</Button>
        <Button variant="ghost">Discret</Button>
        <Button variant="destructive">Supprimer</Button>
        <Button size="sm">Petit</Button>
        <Button disabled>Indisponible</Button>
        <Button loading onClick={() => setClicks(clicks + 1)}>
          Enregistrement
        </Button>
        <a href="#profil" className={buttonClassName({ variant: "outline" })}>
          Lien
        </a>
      </div>
      <p>Clics : {clicks}</p>
      <Alert tone="info" title="Information d'essai" />
      <Alert tone="success" title="Agent enregistré" />
      <Alert tone="warning" title="Budget presque atteint">
        Le détail aide à décider quoi faire.
      </Alert>
      <Alert tone="destructive" title="Enregistrement impossible">
        Le serveur ne répond pas. Vos changements ne sont pas perdus.
      </Alert>
      <EmptyState
        level={3}
        title="Aucun agent"
        description="Créez un premier agent pour lui confier des tâches."
        action={<Button>Créer un agent</Button>}
      />
      <SkeletonGroup className="flex flex-col gap-3">
        <Skeleton className="w-1/3" />
        <Skeleton />
        <Skeleton className="w-2/3" />
      </SkeletonGroup>
    </section>
  );
}

export function Bench() {
  return (
    <main>
      <h1 className="text-3xl font-semibold tracking-tight">Primitives</h1>
      <AgentList />
      <AgentForm />
      <AgentProfile />
      <States />
    </main>
  );
}
