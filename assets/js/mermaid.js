// Congo bundles this file after Mermaid. Keep arrows visible on both page backgrounds.
mermaid.initialize({
  startOnLoad: false,
  theme: 'base',
  fontFamily: 'system-ui, sans-serif',
  themeVariables: {
    primaryColor: '#e0f2fe',
    primaryTextColor: '#0c4a6e',
    primaryBorderColor: '#0369a1',
    lineColor: '#76859a',
    edgeLabelBackground: '#f1f5f9',
    actorBkg: '#e0f2fe',
    actorBorder: '#0369a1',
    actorTextColor: '#0c4a6e',
    actorLineColor: '#76859a',
    signalColor: '#76859a',
    noteBkgColor: '#fef3c7',
    noteTextColor: '#78350f',
    noteBorderColor: '#b45309',
  },
  flowchart: { nodeSpacing: 22, rankSpacing: 36, padding: 10, wrappingWidth: 180 },
  sequence: { width: 100, height: 42, actorMargin: 24, wrap: true },
});
