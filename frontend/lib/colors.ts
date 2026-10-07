// One stable colour per staff member so the rota is scannable at a glance.
// Full class strings (not built dynamically) so Tailwind can see them.
const PALETTE = [
  "bg-[#EFEEFF] text-[#4B42D6] ring-[#D9D6FF]",
  "bg-[#E6F6EE] text-[#17794A] ring-[#C6EBD7]",
  "bg-[#FDF0E1] text-[#A1580B] ring-[#F6DDBD]",
  "bg-[#E5F2FB] text-[#1D6A9E] ring-[#C5E1F4]",
  "bg-[#FCE9EF] text-[#B02A59] ring-[#F5CCDA]",
  "bg-[#EEF4E2] text-[#55791A] ring-[#D7E6BC]",
  "bg-[#F3EAFB] text-[#7D35B5] ring-[#E2CFF4]",
  "bg-[#E3F5F5] text-[#16736F] ring-[#C1E7E5]",
  "bg-[#FBEFE6] text-[#A44A1C] ring-[#F3D8C6]",
  "bg-[#ECEDF3] text-[#41455E] ring-[#D7D9E4]",
] as const;

export function staffColor(staffId: number): string {
  return PALETTE[staffId % PALETTE.length] ?? PALETTE[0];
}
