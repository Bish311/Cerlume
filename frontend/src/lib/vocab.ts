export const VOCAB = {
  category: [
    'sofa', 'armchair', 'side-table', 'coffee-table', 'dining-table', 'dining-chair', 'stool',
    'bench', 'rug', 'lamp', 'bed', 'mattress', 'shelf', 'bookcase', 'desk', 'office-chair',
    'cabinet', 'dresser', 'tv-stand', 'mirror', 'curtain', 'cushion', 'vase', 'planter',
    'shoes', 'boots', 'sandals', 'handbag', 'hat', 'backpack', 'wallet', 'stationery', 'pen',
    'notebook', 'tent', 'sleeping-bag', 'camping-gear', 'cookware', 'kitchen-tool', 'knife', 'cup',
    'phone-case', 'headphones', 'speaker', 'keyboard', 'mouse', 'computer-accessory', 'tripod',
    'toy', 'puzzle', 'other',
  ],
  colour: [
    'black', 'white', 'grey', 'beige', 'brown', 'tan', 'cream', 'red', 'orange', 'yellow',
    'green', 'blue', 'navy', 'purple', 'pink', 'gold', 'silver', 'multicolour', 'clear', 'other',
  ],
  material: [
    'wood', 'metal', 'fabric', 'leather', 'velvet', 'glass', 'marble', 'plastic', 'rattan',
    'wicker', 'bamboo', 'ceramic', 'stone', 'wool', 'cotton', 'linen', 'faux-leather', 'foam',
    'nylon', 'canvas', 'stainless-steel', 'rubber', 'paper', 'silicone', 'other',
  ],
  style: [
    'modern', 'contemporary', 'mid-century', 'scandinavian', 'industrial', 'rustic',
    'traditional', 'farmhouse', 'bohemian', 'minimalist', 'coastal', 'vintage', 'art-deco',
    'glam', 'transitional', 'casual', 'sporty', 'other',
  ],
  shape: [
    'rectangular', 'square', 'round', 'oval', 'l-shaped', 'u-shaped', 'curved', 'hexagonal',
    'octagonal', 'triangular', 'cylindrical', 'cube', 'tapered', 'irregular', 'other',
  ],
} as const

export type VocabField = keyof typeof VOCAB
export const VOCAB_FIELDS = Object.keys(VOCAB) as VocabField[]
