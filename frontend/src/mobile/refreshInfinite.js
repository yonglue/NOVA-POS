/**
 * 刷新无限列表时只拉第一页，与已加载的后续页按 id 合并并去重，
 * 既能拿到最新数据，又不会把已加载的 60/80 条覆盖成 20 条或丢滚动位置。
 */
export function mergeRefreshedFirstPage(oldData, firstPage, getKey = (item) => item?.id) {
  if (!oldData?.pages?.length || !firstPage) return oldData;
  const seen = new Set();
  const pages = [firstPage, ...oldData.pages.slice(1)].map((page) => {
    const items = [];
    for (const item of page?.items || []) {
      const key = getKey(item);
      if (key != null) {
        if (seen.has(key)) continue;
        seen.add(key);
      }
      items.push(item);
    }
    return { ...(page || {}), items };
  });
  return { ...oldData, pages };
}