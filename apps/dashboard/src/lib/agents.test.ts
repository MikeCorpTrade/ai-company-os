import { expect, it } from "vitest";

import { agentListHref, readListParams } from "./agents";

it("ne garde que les filtres connus et remplis", () => {
  expect(
    readListParams({
      search: "ana lyste",
      status: "",
      level: "  ",
      department: ["ventes", "finance"],
      cursor: undefined,
      limit: "1000",
    }),
  ).toEqual({ search: "ana lyste", department: "finance" });
});

it("transmet une valeur inconnue sans la juger : l'API répondra", () => {
  expect(readListParams({ status: "absent" })).toEqual({ status: "absent" });
});

it("encode les filtres dans l'adresse", () => {
  expect(agentListHref({})).toBe("/agents");
  expect(agentListHref({ search: "a&b=c", level: "lead" })).toBe(
    "/agents?search=a%26b%3Dc&level=lead",
  );
});
