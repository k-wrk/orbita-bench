@extends('layout')

@section('content')
<section>
  <p>Rendered <strong>{{ $total }}</strong> posts with {{ $stack }}.</p>
  <table>
    <thead>
      <tr>
        <th>ID</th>
        <th>Title</th>
        <th>Author</th>
        <th>Tag</th>
        <th>Views</th>
      </tr>
    </thead>
    <tbody>
      @forelse ($posts as $post)
        <tr>
          <td>{{ $post->id }}</td>
          <td>{{ $post->title }}</td>
          <td>{{ $post->author }}</td>
          <td><span class="badge">{{ $post->tag }}</span></td>
          <td>{{ $post->views }}</td>
        </tr>
      @empty
        <tr><td colspan="5">No posts found.</td></tr>
      @endforelse
    </tbody>
  </table>
</section>
@endsection
