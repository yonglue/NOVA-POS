import { describe, expect, it } from "vitest";
import {
  buildClientFormFromProfile,
  buildClientPayload,
  createBlankClientForm,
  normalizeClientRifNumber,
  normalizeClientTaxAgentType,
  splitClientRif,
} from "./clientForm";

describe("clientForm shared helper", () => {
  it("splits RIF stored as legal id into type and number", () => {
    expect(splitClientRif("J-12345678-9")).toEqual({ rif_type: "J", rif_number: "12345678-9" });
    expect(splitClientRif("v12345678")).toEqual({ rif_type: "V", rif_number: "12345678" });
    expect(splitClientRif("", { rif_type: "e", rif_number: "123" })).toEqual({
      rif_type: "E",
      rif_number: "123",
    });
  });

  it("normalizes RIF number input and tax agent types", () => {
    expect(normalizeClientRifNumber("j-12345678-9abc")).toBe("12345678-9");
    expect(normalizeClientRifNumber("-123")).toBe("123");
    expect(normalizeClientTaxAgentType("ordinario", true)).toBe("NONE");
    expect(normalizeClientTaxAgentType("", true)).toBe("SPE");
    expect(normalizeClientTaxAgentType("state")).toBe("STATE");
  });

  it("hydrates the edit form from /edit-profile without dropping fields", () => {
    const form = buildClientFormFromProfile({
      id: 7,
      name: "Comercial Yimy",
      client_code: "CLI-007",
      store_name: "Abastos",
      client_type: "Mayor 1",
      phone: "04141234567",
      address: "Caracas",
      rif_or_cedula: "J-12345678-9",
      notes: "Fiar",
      credit_limit: 200,
      discount_percent: 5,
      payment_terms: 30,
      tax_agent_type: "SPE",
      spe_valid_until: "2027-01-01",
      is_special_taxpayer: true,
    });
    expect(form.rif_type).toBe("J");
    expect(form.rif_number).toBe("12345678-9");
    expect(form.tax_agent_type).toBe("SPE");
    expect(form.spe_valid_until).toBe("2027-01-01");
    expect(form.phone).toBe("04141234567");
    expect(form.address).toBe("Caracas");
  });

  it("builds PUT payload with combined RIF, numeric fields and SPE date", () => {
    const form = {
      ...createBlankClientForm(),
      id: 7,
      name: "Comercial Yimy",
      rif_type: "J",
      rif_number: "12345678-9",
      tax_agent_type: "SPE",
      spe_valid_until: "2027-01-01",
      credit_limit: "200",
      discount_percent: "5.5",
      payment_terms: "",
    };
    const { payload, error } = buildClientPayload(form);
    expect(error).toBeUndefined();
    expect(payload.rif_or_cedula).toBe("J-12345678-9");
    expect(payload.rif_type).toBeUndefined();
    expect(payload.rif_number).toBeUndefined();
    expect(payload.credit_limit).toBe(200);
    expect(payload.discount_percent).toBe(5.5);
    expect(payload.payment_terms).toBe(0);
    expect(payload.is_special_taxpayer).toBe(true);
    expect(payload.spe_valid_until).toBe("2027-01-01");
  });

  it("clears SPE date and validates RIF formats", () => {
    const normal = buildClientPayload({
      ...createBlankClientForm(),
      name: "Cliente",
      tax_agent_type: "NONE",
      spe_valid_until: "2027-01-01",
    });
    expect(normal.payload.spe_valid_until).toBeNull();
    expect(normal.payload.is_special_taxpayer).toBe(false);

    expect(
      buildClientPayload({ ...createBlankClientForm(), rif_number: "123" }).error,
    ).toBe("Formato de RIF inválido: 8-9 dígitos, con guion de verificación opcional.");
    expect(
      buildClientPayload(
        { ...createBlankClientForm(), tax_agent_type: "SPE" },
        { requireTaxIdentity: true },
      ).error,
    ).toBe("Indique el RIF del cliente para facturación fiscal.");
  });
});