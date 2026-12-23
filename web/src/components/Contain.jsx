import React from "react";

// Keeps a failure in one part, such as a chunk that will not download, from
// taking the rest of the page with it.
export default class Contain extends React.Component {
  state = { failed: false };

  box = React.createRef();

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch() {
    this.box.current?.scrollIntoView({ block: "nearest" });
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div ref={this.box} className="load-error contained" role="alert">
        <p>{this.props.message}</p>
        <button type="button" className="chip" onClick={this.props.onClose}>Close</button>
      </div>
    );
  }
}
