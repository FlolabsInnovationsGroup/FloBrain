import Image, { type ImageProps } from "next/image";

type ShellImageProps = Omit<ImageProps, "alt" | "unoptimized"> & {
  alt?: string;
};

/** Shell artwork. SVGs stay unoptimized so the drawn size is preserved. */
export function ShellImage({ alt = "", width, height, style, ...props }: ShellImageProps) {
  return (
    <Image
      alt={alt}
      unoptimized
      width={width}
      height={height}
      style={{ width, height, ...style }}
      {...props}
    />
  );
}
