/** 供应商列表 BaseTable 列定义。 */
export function buildSupplierColumns({ tExt, commonActions, canViewSupplierDebt }) {
  return [
    {
      key: "name",
      label: tExt.colName,
      headerClass: "px-3",
      cellClass: "px-3 font-bold text-primary whitespace-nowrap",
    },
    {
      key: "rif_or_cedula",
      label: tExt.colRif,
      headerClass: "px-3 w-[148px]",
      cellClass: "px-3 whitespace-nowrap font-mono",
    },
    {
      key: "contact_person",
      label: tExt.colContact,
      headerClass: "px-3 w-[160px]",
      cellClass: "px-3 whitespace-nowrap",
    },
    {
      key: "phone",
      label: tExt.colPhone,
      headerClass: "px-3 w-[140px]",
      cellClass: "px-3 whitespace-nowrap",
    },
    ...(canViewSupplierDebt
      ? [{
          key: "debt",
          label: tExt.colDebt,
          align: "right",
          headerClass: "px-3 text-right w-[150px]",
          cellClass: "px-3 whitespace-nowrap text-right",
        }]
      : []),
    {
      key: "actions",
      stickyRight: true,
      label: commonActions,
      align: "center",
      headerClass: "px-3 text-center w-[236px]",
      cellClass: "px-3 text-center whitespace-nowrap",
    },
  ];
}
