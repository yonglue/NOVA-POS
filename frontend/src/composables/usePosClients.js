import { ref, watch } from "vue";
import { apiFetch, formatApiError } from "../utils/api.js";
import { pickPrice } from "../utils/pricing.js";
import { toMoney } from "../utils/money.js";

export function usePosClients({
  clientsList,
  productsList,
  cartItems,
  propQuoteClientId,
  propQuoteClientName,
  localClientsList,
  quoteClientName,
  quoteClientId,
  quoteClientRif,
  walkInChosen,
  selectedClientDetails,
  discountOverride,
  clientDiscountPercent,
  isMayor,
  packagingQtyFor,
  wholesaleViewRef,
  emit,
  showToast,
  t,
  tExt,
  localize,
}) {
  const clientModalVisible = ref(false);

  const searchClientsForPicker = async (query) => {
    try {
      const res = await apiFetch(
        `/api/clients/lookup?q=${encodeURIComponent(query)}&limit=50`,
      );
      if (!res.ok) return [];
      const data = await res.json();
      return data.items || [];
    } catch (e) {
      console.error("搜索客户失败", e);
      return [];
    }
  };

  const openClientSearchModal = async () => {
    // 立即用 props 兜底打开弹窗，避免网络阻塞 UI
    localClientsList.value = clientsList.value || [];
    clientModalVisible.value = true;

    // 后台异步补充最新客户列表
    try {
      const res = await apiFetch("/api/clients");
      if (res.ok) localClientsList.value = await res.json();
    } catch (e) {
      console.error("拉取客户列表失败", e);
    }
  };

  const repriceCartForClient = () => {
    (cartItems.value || []).forEach((item) => {
      // 先锁定 Normal：即使商品已归档、商品列表里找不到，也不能把旧 Mayor 档位带进 Detal。
      item.price_tier = "Normal";
      item.tier_manual = false;
      const product = productsList.value?.find(
        (candidate) =>
          candidate.code === item.code &&
          (candidate.brand || "GENERAL") === (item.brand || "GENERAL"),
      );
      if (!product) {
        item.base_price = Number(item.base_price) || 0;
        return;
      }
      // Detal / Facturación 始终用 Normal；客户档位只在 Mayor 生效。
      const basePrice = pickPrice(product, "Normal");
      const packagingQty = packagingQtyFor(product);
      item.base_price = basePrice;
      item.packaging_qty = packagingQty;
      item.packaging_price = toMoney(basePrice * packagingQty);
      item.price =
        (item.unit_code || "base") === "base" ? basePrice : item.packaging_price;
    });
  };

  const upsertLocalClient = (client) => {
    if (!client?.id) return;
    const existingIndex = localClientsList.value.findIndex(
      (c) => String(c.id) === String(client.id),
    );
    if (existingIndex >= 0) {
      localClientsList.value.splice(existingIndex, 1, {
        ...localClientsList.value[existingIndex],
        ...client,
      });
    } else {
      localClientsList.value = [...localClientsList.value, client];
    }
  };

  const selectClient = (client) => {
    walkInChosen.value = !client;
    if (!client) {
      quoteClientName.value = "Consumidor final";
      quoteClientId.value = null;
      quoteClientRif.value = "";
    } else {
      quoteClientName.value = client?.name || "";
      quoteClientId.value = client?.id ?? null;
      quoteClientRif.value = client?.rif_or_cedula || client?.rif || "";
    }
    repriceCartForClient(client?.client_type || "Normal");
    clientModalVisible.value = false;
  };

  // clients:view 不再返回 RIF；POS 只按当前选中的客户拉取开票最小资料。
  let invoiceProfileRequest = 0;
  const loadInvoiceProfile = async (clientId) => {
    if (!clientId) return;
    const requestId = ++invoiceProfileRequest;
    try {
      const res = await apiFetch(`/api/clients/${clientId}/invoice-profile`);
      if (!res.ok) return;
      const data = await res.json();
      if (requestId === invoiceProfileRequest && String(quoteClientId.value) === String(clientId)) {
        quoteClientRif.value = data.rif_or_cedula || "";
      }
    } catch (e) {
      console.error("拉取客户开票资料失败", e);
    }
  };

  watch(
    () => quoteClientId.value,
    (clientId) => {
      if (clientId) loadInvoiceProfile(clientId);
    },
    { immediate: true },
  );

  // 移除了原本会覆盖用户当前选择的 watch（props 仅作初始化兜底）
  // POS 页面以收银员当前选择为准


  const setDiscountPercent = (value) => {
    const next = Math.min(100, Math.max(0, Math.round((Number(value) || 0) * 100) / 100));
    discountOverride.value = next === clientDiscountPercent.value ? null : next;
  };
  const resetClientDiscount = () => {
    discountOverride.value = null;
  };
  watch(
    selectedClientDetails,
    () => {
      discountOverride.value = null;
    },
    { flush: "post" },
  );

  // 报价页会通过共享购物车状态回填客户；父层传入后同步到本页，
  // 让客户类型价和折扣立即生效。
  watch(
    () => propQuoteClientId.value,
    (id) => {
      if (String(id ?? "") !== String(quoteClientId.value ?? "")) {
        quoteClientId.value = id ?? null;
        discountOverride.value = null;
      }
    },
    { immediate: true },
  );
  watch(
    () => propQuoteClientName.value,
    (name) => {
      if (name && name !== quoteClientName.value) quoteClientName.value = name;
    },
    { immediate: true },
  );

  const clearClient = () => {
    quoteClientName.value = "";
    quoteClientId.value = null;
    quoteClientRif.value = "";
    walkInChosen.value = false;
  };

  const newClientModalVisible = ref(false);
  const isSavingClient = ref(false);
  const editClientModalVisible = ref(false);
  const editingClient = ref({});
  const isSavingEditedClient = ref(false);

  const openEditClient = async (client) => {
    if (!client?.id) return;
    try {
      // 选客列表是脱敏/精简数据，直接回写会清空地址、备注和信用额度。
      // 编辑前取一次完整档案，保证弹窗里看到的就是库里的值。
      const res = await apiFetch(`/api/clients/${client.id}/edit-profile`);
      if (!res.ok) {
        showToast(formatApiError(await res.json(), res.status), "error");
        return;
      }
      editingClient.value = await res.json();
      clientModalVisible.value = false;
      editClientModalVisible.value = true;
    } catch (e) {
      showToast(tExt.value.error || localize("No se pudo abrir el cliente"), "error");
    }
  };

  const saveEditedClient = async (form) => {
    const clientId = editingClient.value?.id;
    if (!clientId) return;
    const payload = {
      ...editingClient.value,
      ...form,
      name: String(form.name || "").trim(),
      client_code: String(form.client_code || "").trim(),
      store_name: String(form.store_name || "").trim(),
      address: String(form.address || "").trim(),
      phone: String(form.phone || "").trim(),
      rif_or_cedula: String(form.rif_or_cedula || "").trim().toUpperCase(),
      notes: String(form.notes || "").trim(),
      credit_limit: Math.max(0, Number(form.credit_limit) || 0),
      discount_percent: Math.min(100, Math.max(0, Number(form.discount_percent) || 0)),
      payment_terms: Math.max(0, Math.trunc(Number(form.payment_terms) || 0)),
    };
    if (!payload.name) {
      showToast(tExt.value.errorRequired, "error");
      return;
    }
    isSavingEditedClient.value = true;
    try {
      const res = await apiFetch(`/api/clients/${clientId}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      if (!res.ok) {
        let message = "Error";
        try {
          message = formatApiError(await res.json(), res.status);
        } catch (e) {}
        showToast(message, "error");
        return;
      }
      const data = await res.json();
      upsertLocalClient(data);
      if (String(quoteClientId.value) === String(clientId)) {
        quoteClientName.value = data.name || quoteClientName.value;
        quoteClientRif.value = data.rif_or_cedula || data.rif || "";
        repriceCartForClient(data.client_type || "Normal");
      }
      editClientModalVisible.value = false;
      clientModalVisible.value = true;
      showToast(tExt.value.toastClientUpdated || "Cliente actualizado", "success");
      emit("refresh-clients");
    } catch (e) {
      showToast("" + tExt.value.error, "error");
    } finally {
      isSavingEditedClient.value = false;
    }
  };

  const closeNewClientModal = () => {
    // 保存中禁止关闭，避免请求回来时弹窗状态错乱
    if (isSavingClient.value) return;
    newClientModalVisible.value = false;
  };
  const newClientForm = ref({
    name: "",
    client_code: "",
    store_name: "",
    phone: "",
    rif_type: "V",
    rif_number: "",
    address: "",
    credit_limit: 500,
    discount_percent: 0,
    payment_terms: 30,
    client_type: "Normal",
    notes: "",
    tax_agent_type: "NONE",
    spe_valid_until: "",
  });

  const prepareCreateClient = (nameToCreate, clientType = "Normal") => {
    // WholesaleOrderView 传来的 "Mayorista" 对应价目表里的 "Mayor 1"。
    const normalizedType = clientType === "Mayorista" ? "Mayor 1" : clientType;
    newClientForm.value = {
      name: nameToCreate || "",
      client_code: "",
      store_name: "",
      phone: "",
      rif_type: "V",
      rif_number: "",
      address: "",
      credit_limit: 500,
      discount_percent: 0,
      payment_terms: 30,
      client_type: normalizedType,
      notes: "",
      tax_agent_type: "NONE",
      spe_valid_until: "",
    };
    clientModalVisible.value = false;
    newClientModalVisible.value = true;
  };

  const saveNewClient = async (clientData = null) => {
    const form = clientData && typeof clientData === "object" ? clientData : newClientForm.value;
    const name = String(form.name || "").trim();
    if (!name) {
      showToast(tExt.value.errorRequired, "error");
      return;
    }

    const rif = String(
      form.rif_or_cedula ||
        (form.rif_number ? `${form.rif_type || "V"}-${form.rif_number}` : ""),
    ).trim();
    const rawPhone = String(form.phone || "").trim();
    const phoneDigits = rawPhone.replace(/\D/g, "");
    const phone = rawPhone.startsWith("+")
      ? rawPhone
      : phoneDigits.length === 10
        ? `+58${phoneDigits}`
        : rawPhone;

    const payload = {
      name,
      client_code: String(form.client_code || "").trim(),
      store_name: String(form.store_name || "").trim(),
      rif_or_cedula: rif,
      phone,
      address: String(form.address || "").trim(),
      credit_limit: Math.max(0, Number(form.credit_limit) || 0),
      discount_percent: Math.min(100, Math.max(0, Number(form.discount_percent) || 0)),
      payment_terms: Math.max(0, Math.trunc(Number(form.payment_terms) || 0)),
      client_type: form.client_type || "Normal",
      notes: String(form.notes || "").trim(),
      tax_agent_type: form.tax_agent_type || "NONE",
      spe_valid_until:
        form.tax_agent_type === "SPE" ? form.spe_valid_until || null : null,
      is_special_taxpayer:
        form.is_special_taxpayer ?? form.tax_agent_type !== "NONE",
    };

    isSavingClient.value = true;
    try {
      const res = await apiFetch("/api/clients", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      if (res.ok) {
        const created = await res.json();
        newClientModalVisible.value = false;
        upsertLocalClient(created);
        quoteClientName.value = created.name;
        quoteClientId.value = created.id ?? null;
        quoteClientRif.value = created.rif_or_cedula || created.rif || "";
        repriceCartForClient(created.client_type || "Normal");
        if (isMayor.value) wholesaleViewRef.value?.addNewClient?.(created);
        clientModalVisible.value = false;
        showToast("" + tExt.value.toastClientCreated, "success");
        emit("refresh-clients");
      } else {
        let errorMsg = "Unknown Error";
        try {
          const err = await res.json();
          errorMsg = formatApiError(err, res.status);
        } catch (e) {}
        showToast(`${errorMsg}`, "error");
      }
    } catch (e) {
      showToast("" + t.value.common.error, "error");
    } finally {
      isSavingClient.value = false;
    }
  };

  return {
    clientModalVisible,
    searchClientsForPicker,
    openClientSearchModal,
    repriceCartForClient,
    upsertLocalClient,
    selectClient,
    loadInvoiceProfile,
    setDiscountPercent,
    resetClientDiscount,
    clearClient,
    newClientModalVisible,
    isSavingClient,
    editClientModalVisible,
    editingClient,
    isSavingEditedClient,
    openEditClient,
    saveEditedClient,
    closeNewClientModal,
    newClientForm,
    prepareCreateClient,
    saveNewClient,
  };
}
