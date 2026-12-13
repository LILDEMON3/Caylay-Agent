declare module 'd3-org-chart' {
  type Datum = import('./types').ChartDatum
  export class OrgChart {
    container(element: HTMLElement): this
    data(nodes: Datum[]): this
    svgHeight(n: number): this
    nodeHeight(size: () => number): this
    nodeWidth(size: () => number): this
    duration(ms: number): this
    initialExpandLevel(level: number): this
    nodeContent(content: (node: { data: Datum }) => string): this
    onNodeClick(action: (node: { data: Datum }) => void): this
    render(): this
    fit(): this
    clear(): void
    zoomIn(): this
    zoomOut(): this
  }
}
